"""Safe, private-by-construction YouTube publishing adapter."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from typing import Callable, Dict, Optional

from margin_of_safety.config.settings import Settings

YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class PublishBlockedError(Exception):
    """Raised when safety, approval, QC, or OAuth gates block an upload."""


def redact_secrets(text: str) -> str:
    """Redact OAuth tokens and client secrets from log/error strings."""
    patterns = [
        r'(client_secret["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+',
        r'(refresh_token["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+',
        r'(access_token["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+',
    ]
    out = text
    for pat in patterns:
        out = re.sub(pat, r"\1[REDACTED]", out, flags=re.IGNORECASE)
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize_metadata(metadata: Dict) -> Dict:
    """Return a sanitized copy of metadata with private status and no scheduling fields."""
    clean = json.loads(json.dumps(metadata))
    for key in list(clean.keys()):
        if key.lower() in {"publishat", "publish_at"} or key.lower().startswith("scheduled"):
            clean.pop(key, None)
    clean["privacyStatus"] = "private"
    return clean


def compute_metadata_hash(metadata: Dict) -> str:
    """Compute deterministic SHA-256 hash of sanitized metadata."""
    canonical = json.dumps(
        sanitize_metadata(metadata),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def is_valid_youtube_id(video_id: str) -> bool:
    return bool(YOUTUBE_ID_RE.match(video_id.strip()))


@dataclass
class UploadResult:
    publish_id: int
    lifecycle_state: str
    privacy_status: str
    youtube_video_id: str
    dry_run: bool


class YouTubePublisher:
    """Wraps youtubeuploader with strict approval, QC, and private-by-construction gates."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        settings: Settings,
        upload_fn: Optional[Callable[[Path, Dict], str]] = None,
    ) -> None:
        self.conn = conn
        self.settings = settings
        self.upload_fn = upload_fn or self._run_youtubeuploader
        self._ensure_metadata_hash_column()

    def _ensure_metadata_hash_column(self) -> None:
        cols = {
            row[1]
            for row in self.conn.execute("PRAGMA table_info(publishing_records)").fetchall()
        }
        if "metadata_hash" not in cols:
            self.conn.execute(
                "ALTER TABLE publishing_records ADD COLUMN metadata_hash TEXT DEFAULT ''"
            )
            self.conn.commit()

    def _load_metadata_for_job(self, job_id: int, script_id: int) -> Dict:
        meta_row = self.conn.execute(
            "SELECT metadata_json FROM publishing_metadata WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        raw = json.loads(meta_row[0]) if meta_row else {"title": f"Job {job_id}"}
        return sanitize_metadata(raw)

    def validate_oauth(self) -> None:
        secrets = self.settings.youtube_client_secrets
        token = self.settings.youtube_token_cache
        if not secrets or not secrets.exists():
            raise PublishBlockedError(f"Missing OAuth client_secrets.json at {secrets}")
        try:
            data = json.loads(secrets.read_text(encoding="utf-8"))
            if "installed" not in data and "web" not in data:
                raise PublishBlockedError("Invalid client_secrets.json structure")
        except json.JSONDecodeError as exc:
            raise PublishBlockedError(f"Corrupt client_secrets.json: {exc}") from exc
        if not token or not token.exists():
            raise PublishBlockedError(
                f"Missing OAuth token cache at {token}. Run interactive OAuth first."
            )

    def register_for_review(self, job_id: int, video_path: Path) -> int:
        if not video_path.exists():
            raise PublishBlockedError(f"Video file not found: {video_path}")
        qc = self.conn.execute(
            "SELECT overall_status FROM video_qc_reports WHERE job_id = ? ORDER BY qc_id DESC LIMIT 1",
            (job_id,),
        ).fetchone()
        if not qc or qc[0] != "PASS":
            raise PublishBlockedError(f"Job {job_id} has not passed Video QC.")

        job = self.conn.execute(
            "SELECT script_id FROM production_jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
        if not job:
            raise ValueError(f"Job {job_id} not found")
        script_id = int(job[0])
        checksum = sha256_file(video_path)
        meta_hash = compute_metadata_hash(self._load_metadata_for_job(job_id, script_id))
        cur = self.conn.execute(
            """
            INSERT INTO publishing_records (
                job_id, script_id, video_path, video_checksum, metadata_hash,
                lifecycle_state, privacy_status
            ) VALUES (?, ?, ?, ?, ?, 'HUMAN_REVIEW_PENDING', 'private')
            """,
            (job_id, script_id, str(video_path.resolve()), checksum, meta_hash),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def approve_for_private_upload(self, publish_id: int) -> None:
        row = self.conn.execute(
            "SELECT job_id, script_id FROM publishing_records WHERE publish_id = ?",
            (publish_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Publish ID {publish_id} not found")
        meta_hash = compute_metadata_hash(self._load_metadata_for_job(int(row[0]), int(row[1])))
        self.conn.execute(
            "UPDATE publishing_records SET lifecycle_state = 'READY_FOR_PRIVATE_UPLOAD', "
            "metadata_hash = ?, approved_at = datetime('now'), updated_at = datetime('now') "
            "WHERE publish_id = ?",
            (meta_hash, publish_id),
        )
        self.conn.commit()

    def build_uploader_command(
        self, video_path: Path, meta_file: Path, meta_out_file: Path
    ) -> list[str]:
        return [
            self.settings.youtubeuploader_bin,
            "-filename",
            str(video_path),
            "-metaJSON",
            str(meta_file),
            "-metaJSONout",
            str(meta_out_file),
            "-privacy",
            "private",
            "-notify=false",
            "-secrets",
            str(self.settings.youtube_client_secrets),
            "-cache",
            str(self.settings.youtube_token_cache),
            "-quiet",
        ]

    def _run_youtubeuploader(self, video_path: Path, metadata: Dict) -> str:
        if not shutil.which(self.settings.youtubeuploader_bin):
            raise PublishBlockedError(f"'{self.settings.youtubeuploader_bin}' is not installed.")
        clean_meta = sanitize_metadata(metadata)
        meta_file = video_path.with_suffix(".meta.json")
        meta_out_file = video_path.with_suffix(".meta.out.json")
        meta_file.write_text(json.dumps(clean_meta, indent=2), encoding="utf-8")
        if meta_out_file.exists():
            meta_out_file.unlink()

        cmd = self.build_uploader_command(video_path, meta_file, meta_out_file)
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise PublishBlockedError(redact_secrets(proc.stderr or proc.stdout))

        if not meta_out_file.exists():
            raise PublishBlockedError("AMBIGUOUS_UPLOAD: -metaJSONout file missing after exit 0.")
        try:
            out_data = json.loads(meta_out_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise PublishBlockedError(f"AMBIGUOUS_UPLOAD: malformed -metaJSONout JSON: {exc}") from exc

        vid = str(out_data.get("id", "")).strip()
        if not is_valid_youtube_id(vid):
            raise PublishBlockedError(f"AMBIGUOUS_UPLOAD: invalid YouTube video ID '{vid}'.")
        return vid

    def upload_private(self, publish_id: int, dry_run: bool = True) -> UploadResult:
        row = self.conn.execute(
            "SELECT job_id, script_id, video_path, video_checksum, metadata_hash, "
            "lifecycle_state, privacy_status "
            "FROM publishing_records WHERE publish_id = ?",
            (publish_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Publish ID {publish_id} not found")
        job_id, script_id, vpath_str, expected_checksum, expected_meta_hash, state, privacy = row
        vpath = Path(vpath_str)

        if state in {"UPLOADED_PRIVATE", "UPLOAD_IN_PROGRESS", "AMBIGUOUS_MANUAL_RECOVERY", "OAUTH_REAUTH_REQUIRED"}:
            raise PublishBlockedError(
                f"Duplicate/ambiguous/auth-blocked upload: publish_id={publish_id} is '{state}'."
            )
        if state != "READY_FOR_PRIVATE_UPLOAD":
            raise PublishBlockedError(
                f"Upload blocked: publish_id={publish_id} state is '{state}', expected 'READY_FOR_PRIVATE_UPLOAD'."
            )
        if privacy != "private" and not self.settings.youtube_auto_publish:
            raise PublishBlockedError("Public/unlisted upload blocked while YOUTUBE_AUTO_PUBLISH=false.")
        if not vpath.exists() or sha256_file(vpath) != expected_checksum:
            self.conn.execute(
                "UPDATE publishing_records SET lifecycle_state = 'HUMAN_REVIEW_PENDING' WHERE publish_id = ?",
                (publish_id,),
            )
            self.conn.commit()
            raise PublishBlockedError("Video artifact modified or missing after approval; approval invalidated.")

        metadata = self._load_metadata_for_job(int(job_id), int(script_id))
        current_meta_hash = compute_metadata_hash(metadata)
        if expected_meta_hash and current_meta_hash != expected_meta_hash:
            self.conn.execute(
                "UPDATE publishing_records SET lifecycle_state = 'HUMAN_REVIEW_PENDING' WHERE publish_id = ?",
                (publish_id,),
            )
            self.conn.commit()
            raise PublishBlockedError("Metadata modified after approval; approval invalidated.")

        if dry_run:
            return UploadResult(
                publish_id=publish_id,
                lifecycle_state="READY_FOR_PRIVATE_UPLOAD",
                privacy_status="private",
                youtube_video_id="DRY_RUN_VIDEO_ID",
                dry_run=True,
            )

        if not self.settings.youtube_enabled:
            raise PublishBlockedError("Live upload blocked: YOUTUBE_ENABLED=false.")
        self.validate_oauth()

        self.conn.execute(
            "UPDATE publishing_records SET lifecycle_state = 'UPLOAD_IN_PROGRESS' WHERE publish_id = ?",
            (publish_id,),
        )
        self.conn.commit()
        try:
            yt_id = self.upload_fn(vpath, metadata)
            if not is_valid_youtube_id(yt_id):
                raise PublishBlockedError(f"AMBIGUOUS_UPLOAD: invalid YouTube video ID '{yt_id}'.")
            self.conn.execute(
                "UPDATE publishing_records SET lifecycle_state = 'UPLOADED_PRIVATE', "
                "youtube_video_id = ?, uploaded_at = datetime('now') WHERE publish_id = ?",
                (yt_id, publish_id),
            )
            self.conn.commit()
            return UploadResult(
                publish_id=publish_id,
                lifecycle_state="UPLOADED_PRIVATE",
                privacy_status="private",
                youtube_video_id=yt_id,
                dry_run=False,
            )
        except Exception as exc:
            err = redact_secrets(str(exc))
            if "invalid_grant" in err.lower():
                new_state = "OAUTH_REAUTH_REQUIRED"
            elif "AMBIGUOUS_UPLOAD" in err:
                new_state = "AMBIGUOUS_MANUAL_RECOVERY"
            else:
                new_state = "UPLOAD_FAILED"
            self.conn.execute(
                "UPDATE publishing_records SET lifecycle_state = ?, error_message = ?, "
                "retry_count = retry_count + 1 WHERE publish_id = ?",
                (new_state, err, publish_id),
            )
            self.conn.commit()
            raise PublishBlockedError(f"Upload failed ({new_state}): {err}") from exc
