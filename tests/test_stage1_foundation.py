"""Stage 1 foundation tests for Margin of Safety Agent."""

from pathlib import Path
import tempfile
import unittest

from margin_of_safety.config.settings import Settings
from margin_of_safety.storage.database import init_db


class TestStage1Foundation(unittest.TestCase):
    def test_settings_load_defaults(self) -> None:
        settings = Settings.load(env_file=Path("/nonexistent/.env"))
        self.assertTrue(settings.dry_run)
        self.assertEqual(settings.timezone, "Asia/Kolkata")
        self.assertEqual(settings.ollama_model, "qwen2.5:7b-instruct")

    def test_sqlite_schema_initialization(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.db"
            conn = init_db(db_path)
            try:
                rows = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;"
                ).fetchall()
                tables = {r[0] for r in rows}
                expected = {
                    "topics",
                    "research_sources",
                    "factual_claims",
                    "scripts",
                    "production_runs",
                    "uploads",
                    "error_logs",
                }
                self.assertTrue(expected.issubset(tables))
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
