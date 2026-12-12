"""Publishing metadata generator for approved scripts."""

import json
import sqlite3
from typing import Dict


class MetadataPackager:
    """Generates structured YouTube publishing metadata JSON."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def generate(self, script_id: int) -> Dict:
        row = self.conn.execute(
            "SELECT topic_id, format_type, primary_title, alternative_titles_json, is_synthetic "
            "FROM scripts_v2 WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Script ID {script_id} not found")
        topic_id, fmt, title, alt_json, is_synthetic = row

        sources = self.conn.execute(
            "SELECT agency, source_title, source_url FROM research_sources_v2 WHERE topic_id = ?",
            (topic_id,),
        ).fetchall()
        source_lines = [f"- {ag}: {st} ({su})" for ag, st, su in sources]

        description = (
            f"{title}\n\n"
            "Margin of Safety — Every failure rewrites the blueprint.\n\n"
            "Primary Sources:\n" + ("\n".join(source_lines) if source_lines else "- Pending source verification")
        )

        metadata = {
            "script_id": script_id,
            "title": title,
            "alternative_titles": json.loads(alt_json or "[]"),
            "description": description,
            "thumbnail_concept": "Dark blueprint schematic with cyan normal load path and red failure point",
            "thumbnail_text": "WHY IT FAILED",
            "tags": ["engineering", "forensic engineering", "margin of safety", "systems failure"],
            "categoryId": "28",
            "language": "en",
            "format": fmt,
            "privacyStatus": "private",
            "synthetic_content_disclosure": bool(is_synthetic),
        }

        self.conn.execute(
            "INSERT OR REPLACE INTO publishing_metadata (script_id, metadata_json) VALUES (?, ?)",
            (script_id, json.dumps(metadata, indent=2)),
        )
        self.conn.commit()
        return metadata
