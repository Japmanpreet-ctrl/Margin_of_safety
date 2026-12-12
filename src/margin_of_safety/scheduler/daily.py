"""Local Mac daily workflow scheduler (stops at human approval boundary)."""

import sqlite3
from typing import Dict

from margin_of_safety.config.settings import Settings


class DailyScheduler:
    """Runs the daily preparation pipeline and stops at HUMAN_REVIEW_PENDING."""

    def __init__(self, conn: sqlite3.Connection, settings: Settings) -> None:
        self.conn = conn
        self.settings = settings

    def run_once(self, force_manual: bool = False) -> Dict:
        if not self.settings.daily_automation_enabled and not force_manual:
            return {
                "status": "disabled",
                "reason": "DAILY_AUTOMATION_ENABLED=false",
                "topics_processed": 0,
            }

        cur = self.conn.execute(
            "INSERT INTO daily_runs (timezone, status) VALUES (?, 'running')",
            (self.settings.timezone,),
        )
        run_id = int(cur.lastrowid)
        self.conn.commit()

        # Count topics awaiting research or review; never auto-approve or auto-upload
        pending = self.conn.execute(
            "SELECT COUNT(*) FROM topic_candidates WHERE status = 'unverified'"
        ).fetchone()[0]

        self.conn.execute(
            "UPDATE daily_runs SET status = 'awaiting_human_approval', topics_processed = ?, "
            "finished_at = datetime('now') WHERE run_id = ?",
            (int(pending), run_id),
        )
        self.conn.commit()
        return {
            "run_id": run_id,
            "timezone": self.settings.timezone,
            "status": "awaiting_human_approval",
            "unverified_topics_in_queue": int(pending),
            "auto_uploaded": False,
        }
