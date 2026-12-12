"""OpenMontage (`animation` pipeline) integration and handoff adapter."""

from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
from typing import Dict, Optional


class ProductionBlockedError(Exception):
    """Raised when a script is unapproved, duplicate, or missing prerequisites."""


@dataclass
class ProductionJob:
    job_id: int
    script_id: int
    script_version: int
    pipeline_name: str
    rendering_engine: str
    status: str
    handoff_dir: Path
    is_test_only: bool


class OpenMontageAdapter:
    """Prepares validated Stage 3 artifacts for OpenMontage's `animation` pipeline."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        output_root: Path,
        openmontage_dir: Optional[Path] = None,
    ) -> None:
        self.conn = conn
        self.output_root = output_root
        self.openmontage_dir = openmontage_dir

    def is_openmontage_installed(self) -> bool:
        return bool(self.openmontage_dir and self.openmontage_dir.exists())

    def prepare_job(self, script_id: int, is_test_only: bool = False) -> ProductionJob:
        row = self.conn.execute(
            "SELECT version, status, format_type, primary_title, full_narration, is_synthetic "
            "FROM scripts_v2 WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Script ID {script_id} not found")
        version, status, fmt, title, narration, is_syn = row

        if status != "approved":
            raise ProductionBlockedError(
                f"Script {script_id} (status='{status}') must be 'approved' before production."
            )

        existing = self.conn.execute(
            "SELECT job_id, status, openmontage_project_path FROM production_jobs WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        if existing:
            raise ProductionBlockedError(
                f"Duplicate production job blocked: script {script_id} already has job_id={existing[0]} ({existing[1]})."
            )

        sb_row = self.conn.execute(
            "SELECT storyboard_id FROM storyboards WHERE script_id = ? ORDER BY storyboard_id DESC LIMIT 1",
            (script_id,),
        ).fetchone()
        storyboard_id = int(sb_row[0]) if sb_row else None

        job_dir = (self.output_root / f"job_script_{script_id}_v{version}").resolve()
        job_dir.mkdir(parents=True, exist_ok=True)

        cur = self.conn.execute(
            """
            INSERT INTO production_jobs (
                script_id, script_version, storyboard_id, openmontage_project_path,
                pipeline_name, rendering_engine, status, is_test_only
            ) VALUES (?, ?, ?, ?, 'animation', 'remotion', 'prepared', ?)
            """,
            (script_id, version, storyboard_id, str(job_dir), 1 if (is_test_only or is_syn) else 0),
        )
        self.conn.commit()
        job_id = int(cur.lastrowid)

        return ProductionJob(
            job_id=job_id,
            script_id=script_id,
            script_version=version,
            pipeline_name="animation",
            rendering_engine="remotion",
            status="prepared",
            handoff_dir=job_dir,
            is_test_only=bool(is_test_only or is_syn),
        )

    def export_handoff(self, job_id: int) -> Path:
        row = self.conn.execute(
            "SELECT script_id, script_version, storyboard_id, openmontage_project_path, is_test_only "
            "FROM production_jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Production job {job_id} not found")
        script_id, version, sb_id, proj_path, is_test_only = row
        job_dir = Path(proj_path)
        job_dir.mkdir(parents=True, exist_ok=True)

        script_row = self.conn.execute(
            "SELECT primary_title, format_type, full_narration FROM scripts_v2 WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        scenes = []
        if sb_id is not None:
            scene_rows = self.conn.execute(
                "SELECT scene_order, scene_type, estimated_duration, visual_objective, "
                "visual_description, highlighted_failure_point, aspect_ratio "
                "FROM storyboard_scenes WHERE storyboard_id = ? ORDER BY scene_order",
                (sb_id,),
            ).fetchall()
            scenes = [
                {
                    "scene_order": r[0],
                    "scene_type": r[1],
                    "estimated_duration": r[2],
                    "visual_objective": r[3],
                    "visual_description": r[4],
                    "highlighted_failure_point": r[5],
                    "aspect_ratio": r[6],
                }
                for r in scene_rows
            ]

        handoff: Dict = {
            "job_id": job_id,
            "pipeline": "animation",
            "rendering_engine": "remotion",
            "test_only_not_for_publication": bool(is_test_only),
            "script": {
                "script_id": script_id,
                "version": version,
                "title": script_row[0],
                "format": script_row[1],
                "narration": script_row[2],
            },
            "scenes": scenes,
        }
        handoff_file = job_dir / "openmontage_handoff.json"
        handoff_file.write_text(json.dumps(handoff, indent=2), encoding="utf-8")

        self.conn.execute(
            "UPDATE production_jobs SET status = 'handoff_ready', updated_at = datetime('now') WHERE job_id = ?",
            (job_id,),
        )
        self.conn.commit()
        return handoff_file
