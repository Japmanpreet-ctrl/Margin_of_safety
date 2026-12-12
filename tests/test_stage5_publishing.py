"""Stage 5 offline/mocked tests for safe YouTube publishing and daily scheduler."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from margin_of_safety.config.settings import Settings
from margin_of_safety.production.openmontage_adapter import OpenMontageAdapter
from margin_of_safety.publishing.youtube import (
    PublishBlockedError,
    YouTubePublisher,
    compute_metadata_hash,
    is_valid_youtube_id,
    redact_secrets,
    sanitize_metadata,
)
from margin_of_safety.quality.video_qc import VideoQC
from margin_of_safety.scheduler.daily import DailyScheduler
from margin_of_safety.scripting.evaluator import ScriptEvaluator
from margin_of_safety.scripting.generator import ScriptGenerator
from margin_of_safety.storage.migrations import run_migrations
from margin_of_safety.storyboard.planner import StoryboardPlanner


class TestStage5Publishing(unittest.TestCase):
    def _prepare_qc_passed_job(self, conn, tmpdir: Path):
        cur = conn.execute(
            "INSERT INTO topic_candidates (slug, title, category, engineering_domain, failure_mechanism, overall_score, status) "
            "VALUES ('syn-pub', 'Synthetic Pub', 'structural', 'bridges', 'buckling', 85.0, 'approved')"
        )
        tid = int(cur.lastrowid)
        src = conn.execute(
            "INSERT INTO research_sources_v2 (topic_id, agency, source_title, source_url) "
            "VALUES (?, 'NTSB', 'Synthetic', 'https://example.invalid/r')",
            (tid,),
        )
        conn.execute(
            "INSERT INTO evidence_claims (topic_id, claim_text, evidence_source_id, verification_status) "
            "VALUES (?, 'Claim', ?, 'supported')",
            (tid, int(src.lastrowid)),
        )
        conn.execute(
            "INSERT INTO research_briefs (topic_id, central_question, system_description, normal_operating_conditions, failure_mechanism, readiness_status) "
            "VALUES (?, 'Why?', 'Bridge', 'Normal', 'buckling', 'ready_for_review')",
            (tid,),
        )
        conn.commit()
        s = ScriptGenerator(conn).generate(tid, format_type="short", is_synthetic=True)
        ScriptEvaluator(conn).approve_script(s.script_id, reviewer="test")
        StoryboardPlanner(conn).generate(s.script_id)
        job = OpenMontageAdapter(conn, tmpdir / "out").prepare_job(s.script_id, is_test_only=True)
        mp4 = tmpdir / "demo.mp4"
        mp4.write_bytes(b"valid-mp4-bytes")
        qc = VideoQC(
            conn,
            probe_fn=lambda _: {
                "streams": [
                    {"codec_type": "video", "width": 1080, "height": 1920},
                    {"codec_type": "audio", "codec_name": "aac"},
                ],
                "format": {"duration": "62.0"},
            },
        )
        qc.run_qc(job.job_id, mp4, expected_format="short")
        return job.job_id, s.script_id, mp4

    def test_safety_defaults_and_secret_redaction(self) -> None:
        s = Settings.load(env_file=Path("/nonexistent/.env"))
        self.assertFalse(s.youtube_enabled)
        self.assertEqual(s.youtube_upload_privacy, "private")
        self.assertFalse(s.youtube_auto_publish)
        self.assertFalse(s.daily_automation_enabled)
        redacted = redact_secrets('client_secret="abc123" refresh_token=xyz987')
        self.assertNotIn("abc123", redacted)
        self.assertNotIn("xyz987", redacted)

    def test_sanitize_metadata_removes_scheduling_and_forces_private(self) -> None:
        raw = {
            "title": "Test",
            "privacyStatus": "public",
            "publishAt": "2026-12-31T10:00:00Z",
            "scheduledStartTime": "2026-12-31T10:00:00Z",
        }
        clean = sanitize_metadata(raw)
        self.assertEqual(clean["privacyStatus"], "private")
        self.assertNotIn("publishAt", clean)
        self.assertNotIn("scheduledStartTime", clean)
        self.assertEqual(raw["privacyStatus"], "public")  # original not mutated

    def test_metadata_hash_deterministic_across_key_order(self) -> None:
        m1 = {"title": "A", "tags": ["x", "y"], "privacyStatus": "private"}
        m2 = {"privacyStatus": "private", "tags": ["x", "y"], "title": "A"}
        self.assertEqual(compute_metadata_hash(m1), compute_metadata_hash(m2))

    def test_subprocess_args_and_metajsonout_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            conn = run_migrations(tmp / "test.db")
            try:
                secrets = tmp / "client_secrets.json"
                secrets.write_text('{"installed":{"client_id":"x"}}', encoding="utf-8")
                token = tmp / "request.token"
                token.write_text('{"access_token":"y"}', encoding="utf-8")
                settings = Settings(
                    dry_run=False,
                    log_level="INFO",
                    timezone="Asia/Kolkata",
                    project_root=tmp,
                    data_dir=tmp,
                    output_dir=tmp,
                    sqlite_db_path=tmp / "test.db",
                    openmontage_dir=None,
                    piper_bin="piper",
                    piper_model_path=None,
                    youtubeuploader_bin="youtubeuploader",
                    ollama_base_url="http://localhost:11434",
                    ollama_model="qwen2.5:7b-instruct",
                    youtube_client_secrets=secrets,
                    youtube_token_cache=token,
                    youtube_enabled=True,
                )
                pub = YouTubePublisher(conn, settings)
                mp4 = tmp / "v.mp4"
                mp4.write_bytes(b"mp4")

                def fake_run(cmd, **kwargs):
                    self.assertIn("-privacy", cmd)
                    self.assertEqual(cmd[cmd.index("-privacy") + 1], "private")
                    self.assertIn("-notify=false", cmd)
                    self.assertIn("-secrets", cmd)
                    self.assertIn("-cache", cmd)
                    out_path = Path(cmd[cmd.index("-metaJSONout") + 1])
                    out_path.write_text(json.dumps({"id": "dQw4w9WgXcQ"}), encoding="utf-8")
                    return MagicMock(returncode=0, stdout="", stderr="")

                with patch("shutil.which", return_value="/opt/homebrew/bin/youtubeuploader"), patch(
                    "subprocess.run", side_effect=fake_run
                ):
                    vid = pub._run_youtubeuploader(mp4, {"title": "T", "publishAt": "2026-01-01"})
                    self.assertEqual(vid, "dQw4w9WgXcQ")
                    self.assertTrue(is_valid_youtube_id(vid))
            finally:
                conn.close()

    def test_ambiguous_output_enters_manual_recovery_without_retry(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            conn = run_migrations(tmp / "test.db")
            try:
                job_id, _, mp4 = self._prepare_qc_passed_job(conn, tmp)
                secrets = tmp / "client_secrets.json"
                secrets.write_text('{"installed":{"client_id":"x"}}', encoding="utf-8")
                token = tmp / "request.token"
                token.write_text('{"access_token":"y"}', encoding="utf-8")
                settings = Settings(
                    dry_run=False,
                    log_level="INFO",
                    timezone="Asia/Kolkata",
                    project_root=tmp,
                    data_dir=tmp,
                    output_dir=tmp,
                    sqlite_db_path=tmp / "test.db",
                    openmontage_dir=None,
                    piper_bin="piper",
                    piper_model_path=None,
                    youtubeuploader_bin="youtubeuploader",
                    ollama_base_url="http://localhost:11434",
                    ollama_model="qwen2.5:7b-instruct",
                    youtube_client_secrets=secrets,
                    youtube_token_cache=token,
                    youtube_enabled=True,
                )
                pub = YouTubePublisher(conn, settings, upload_fn=lambda p, m: "not_a_valid_id")
                pid = pub.register_for_review(job_id, mp4)
                pub.approve_for_private_upload(pid)
                with self.assertRaises(PublishBlockedError):
                    pub.upload_private(pid, dry_run=False)
                state = conn.execute(
                    "SELECT lifecycle_state FROM publishing_records WHERE publish_id = ?", (pid,)
                ).fetchone()[0]
                self.assertEqual(state, "AMBIGUOUS_MANUAL_RECOVERY")
                # Subsequent attempt is blocked
                with self.assertRaises(PublishBlockedError):
                    pub.upload_private(pid, dry_run=False)
            finally:
                conn.close()

    def test_approval_checksum_and_metadata_tamper_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            conn = run_migrations(tmp / "test.db")
            try:
                job_id, script_id, mp4 = self._prepare_qc_passed_job(conn, tmp)
                conn.execute(
                    "INSERT INTO publishing_metadata (script_id, metadata_json) VALUES (?, ?)",
                    (script_id, json.dumps({"title": "Original Title"})),
                )
                conn.commit()
                settings = Settings.load(env_file=Path("/nonexistent/.env"))
                pub = YouTubePublisher(conn, settings, upload_fn=lambda p, m: "dQw4w9WgXcQ")
                pid = pub.register_for_review(job_id, mp4)
                pub.approve_for_private_upload(pid)

                # Tamper metadata after approval -> blocks upload & invalidates approval
                conn.execute(
                    "UPDATE publishing_metadata SET metadata_json = ? WHERE script_id = ?",
                    (json.dumps({"title": "Tampered Title"}), script_id),
                )
                conn.commit()
                with self.assertRaises(PublishBlockedError):
                    pub.upload_private(pid, dry_run=True)

                # Fresh approval restores readiness
                pub.approve_for_private_upload(pid)
                res = pub.upload_private(pid, dry_run=True)
                self.assertTrue(res.dry_run)

                # Tamper video after approval -> blocks upload
                mp4.write_bytes(b"tampered-mp4-bytes")
                with self.assertRaises(PublishBlockedError):
                    pub.upload_private(pid, dry_run=True)
            finally:
                conn.close()

    def test_daily_scheduler_disabled_by_default_and_stops_at_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                settings = Settings.load(env_file=Path("/nonexistent/.env"))
                sch = DailyScheduler(conn, settings)
                self.assertEqual(sch.run_once(force_manual=False)["status"], "disabled")
                manual = sch.run_once(force_manual=True)
                self.assertEqual(manual["status"], "awaiting_human_approval")
                self.assertFalse(manual["auto_uploaded"])
            finally:
                conn.close()

    def test_invalid_grant_sets_oauth_reauth_required_without_retry(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            conn = run_migrations(tmp / "test.db")
            try:
                job_id, _, mp4 = self._prepare_qc_passed_job(conn, tmp)
                secrets = tmp / "client_secrets.json"
                secrets.write_text('{"installed":{"client_id":"x"}}', encoding="utf-8")
                token = tmp / "request.token"
                token.write_text('{"access_token":"y"}', encoding="utf-8")
                settings = Settings(
                    dry_run=False,
                    log_level="INFO",
                    timezone="Asia/Kolkata",
                    project_root=tmp,
                    data_dir=tmp,
                    output_dir=tmp,
                    sqlite_db_path=tmp / "test.db",
                    openmontage_dir=None,
                    piper_bin="piper",
                    piper_model_path=None,
                    youtubeuploader_bin="youtubeuploader",
                    ollama_base_url="http://localhost:11434",
                    ollama_model="qwen2.5:7b-instruct",
                    youtube_client_secrets=secrets,
                    youtube_token_cache=token,
                    youtube_enabled=True,
                )

                def fail_invalid_grant(p, m):
                    raise PublishBlockedError("oauth2: cannot fetch token: 400 Bad Request invalid_grant")

                pub = YouTubePublisher(conn, settings, upload_fn=fail_invalid_grant)
                pid = pub.register_for_review(job_id, mp4)
                pub.approve_for_private_upload(pid)
                with self.assertRaises(PublishBlockedError):
                    pub.upload_private(pid, dry_run=False)
                state = conn.execute(
                    "SELECT lifecycle_state FROM publishing_records WHERE publish_id = ?", (pid,)
                ).fetchone()[0]
                self.assertEqual(state, "OAUTH_REAUTH_REQUIRED")
                with self.assertRaises(PublishBlockedError):
                    pub.upload_private(pid, dry_run=False)
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
