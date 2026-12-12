"""Asset provenance and path validation manager."""

import hashlib
from pathlib import Path
import sqlite3


class AssetManager:
    """Tracks and validates local production assets in SQLite."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @staticmethod
    def sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    def register_asset(
        self, job_id: int, asset_type: str, file_path: Path, license_status: str = "local_generated"
    ) -> int:
        if not file_path.exists():
            raise FileNotFoundError(f"Asset file does not exist: {file_path}")
        digest = self.sha256_file(file_path)
        cur = self.conn.execute(
            """
            INSERT INTO production_assets (job_id, asset_type, file_path, license_status, sha256_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            (job_id, asset_type, str(file_path.resolve()), license_status, digest),
        )
        self.conn.commit()
        return int(cur.lastrowid)
