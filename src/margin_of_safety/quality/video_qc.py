"""Automated Video Quality Control (QC) and production approval gates."""

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
from typing import Callable, Dict, List, Optional


class ProductionApprovalBlockedError(Exception):
    """Raised when QC failed or is missing, blocking human production approval."""


@dataclass
class QCResult:
    job_id: int
    overall_status: str  # "PASS" | "WARNING" | "FAIL"
    checks: List[Dict[str, str]]


class VideoQC:
    """Validates rendered MP4 files using ffprobe metadata and structural checks."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        ffprobe_bin: str = "ffprobe",
        probe_fn: Optional[Callable[[Path], Dict]] = None,
    ) -> None:
        self.conn = conn
        self.ffprobe_bin = ffprobe_bin
        self.probe_fn = probe_fn or self._default_ffprobe

    def _default_ffprobe(self, mp4_path: Path) -> Dict:
        if not shutil.which(self.ffprobe_bin):
            raise RuntimeError("ffprobe is not installed")
        proc = subprocess.run(
            [
                self.ffprobe_bin,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(mp4_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            raise RuntimeError(f"ffprobe failed on {mp4_path}: {proc.stderr.strip()}")
        return json.loads(proc.stdout)

    def run_qc(
        self,
        job_id: int,
        mp4_path: Path,
        expected_format: str = "short",
        expected_narration_sec: Optional[float] = None,
        is_test_only: bool = False,
        composition_id: Optional[str] = None,
    ) -> QCResult:
        checks: List[Dict[str, str]] = []
        failed = False
        warned = False

        if not mp4_path.exists() or mp4_path.stat().st_size == 0:
            checks.append({"check": "file_exists", "status": "FAIL", "detail": f"Missing or empty: {mp4_path}"})
            failed = True
        else:
            checks.append({"check": "file_exists", "status": "PASS", "detail": f"{mp4_path.stat().st_size} bytes"})
            try:
                probe = self.probe_fn(mp4_path)
                streams = probe.get("streams", [])
                v_streams = [s for s in streams if s.get("codec_type") == "video"]
                a_streams = [s for s in streams if s.get("codec_type") == "audio"]

                if not v_streams:
                    checks.append({"check": "video_stream", "status": "FAIL", "detail": "No video stream found"})
                    failed = True
                else:
                    vs = v_streams[0]
                    w, h = int(vs.get("width", 0)), int(vs.get("height", 0))
                    exp_w, exp_h = (1080, 1920) if expected_format == "short" else (1920, 1080)
                    if (w, h) != (exp_w, exp_h):
                        checks.append({"check": "resolution", "status": "FAIL", "detail": f"Got {w}x{h}, expected {exp_w}x{exp_h}"})
                        failed = True
                    else:
                        checks.append({"check": "resolution", "status": "PASS", "detail": f"{w}x{h}"})

                if not a_streams:
                    checks.append({"check": "audio_stream", "status": "FAIL", "detail": "Missing audio stream"})
                    failed = True
                else:
                    checks.append({"check": "audio_stream", "status": "PASS", "detail": a_streams[0].get("codec_name", "aac")})

                if not is_test_only and composition_id == "MarginOfSafetyDemo":
                    checks.append({"check": "composition_check", "status": "FAIL", "detail": "Test-only composition MarginOfSafetyDemo cannot pass production QC"})
                    failed = True
                elif composition_id:
                    checks.append({"check": "composition_check", "status": "PASS", "detail": composition_id})

                dur = float(probe.get("format", {}).get("duration", 0.0) or 0.0)
                if dur <= 0.0:
                    checks.append({"check": "duration", "status": "FAIL", "detail": f"Invalid duration {dur}s"})
                    failed = True
                else:
                    checks.append({"check": "duration", "status": "PASS", "detail": f"{dur:.2f}s"})

                if expected_narration_sec is not None:
                    diff = abs(dur - expected_narration_sec)
                    if diff > 1.0:
                        checks.append({"check": "narration_match", "status": "FAIL", "detail": f"Video {dur:.2f}s != narration {expected_narration_sec:.2f}s (truncated)"})
                        failed = True
                    else:
                        checks.append({"check": "narration_match", "status": "PASS", "detail": f"diff={diff:.2f}s"})

                if not is_test_only and expected_format == "short":
                    if dur < 15.0 or dur > 75.0:
                        checks.append({"check": "production_duration", "status": "FAIL", "detail": f"Short {dur:.2f}s outside 15-75s"})
                        failed = True
                    else:
                        checks.append({"check": "production_duration", "status": "PASS", "detail": f"{dur:.2f}s"})
            except Exception as exc:
                checks.append({"check": "ffprobe", "status": "FAIL", "detail": str(exc)})
                failed = True

        overall = "FAIL" if failed else ("WARNING" if warned else "PASS")
        self.conn.execute(
            "INSERT INTO video_qc_reports (job_id, overall_status, checks_json) VALUES (?, ?, ?)",
            (job_id, overall, json.dumps(checks)),
        )
        self.conn.execute(
            "UPDATE production_jobs SET status = ?, updated_at = datetime('now') WHERE job_id = ?",
            ("qc_passed" if overall == "PASS" else "qc_failed", job_id),
        )
        self.conn.commit()
        return QCResult(job_id=job_id, overall_status=overall, checks=checks)

    def approve_production(self, job_id: int, reviewer: str = "human", notes: str = "") -> int:
        row = self.conn.execute(
            "SELECT overall_status FROM video_qc_reports WHERE job_id = ? ORDER BY qc_id DESC LIMIT 1",
            (job_id,),
        ).fetchone()
        if not row or row[0] == "FAIL":
            raise ProductionApprovalBlockedError(
                f"Cannot approve job {job_id}: QC report is missing or FAILED."
            )
        cur = self.conn.execute(
            "INSERT INTO production_approvals (job_id, decision, reviewer, notes) VALUES (?, 'approved', ?, ?)",
            (job_id, reviewer, notes),
        )
        self.conn.execute(
            "UPDATE production_jobs SET status = 'approved', updated_at = datetime('now') WHERE job_id = ?",
            (job_id,),
        )
        self.conn.commit()
        return int(cur.lastrowid)
