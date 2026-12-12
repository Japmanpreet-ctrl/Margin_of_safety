"""Stage 4 automated tests for OpenMontage handoff, Piper, AssetManager, and VideoQC."""

import json
from pathlib import Path
import tempfile
import unittest

from margin_of_safety.production.asset_manager import AssetManager
from margin_of_safety.production.openmontage_adapter import OpenMontageAdapter, ProductionBlockedError
from margin_of_safety.production.piper_adapter import PiperAdapter, PiperError
from margin_of_safety.quality.video_qc import ProductionApprovalBlockedError, VideoQC
from margin_of_safety.scripting.evaluator import ScriptEvaluator
from margin_of_safety.scripting.generator import ScriptGenerator
from margin_of_safety.storage.migrations import run_migrations
from margin_of_safety.storyboard.planner import StoryboardPlanner


class TestStage4Production(unittest.TestCase):
    def _create_approved_script(self, conn) -> int:
        cur = conn.execute(
            "INSERT INTO topic_candidates (slug, title, category, engineering_domain, failure_mechanism, overall_score, status) "
            "VALUES ('syn-prod', 'Synthetic Production Demo', 'structural', 'bridges', 'buckling', 85.0, 'approved')"
        )
        tid = int(cur.lastrowid)
        src = conn.execute(
            "INSERT INTO research_sources_v2 (topic_id, agency, source_title, source_url) "
            "VALUES (?, 'NTSB', 'Synthetic Report', 'https://example.invalid/r')",
            (tid,),
        )
        conn.execute(
            "INSERT INTO evidence_claims (topic_id, claim_text, evidence_source_id, verification_status) "
            "VALUES (?, 'Synthetic claim', ?, 'supported')",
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
        return s.script_id

    def test_unapproved_and_duplicate_production_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                om = OpenMontageAdapter(conn, Path(tmpdir) / "out")
                sid = self._create_approved_script(conn)
                job = om.prepare_job(sid, is_test_only=True)
                handoff_path = om.export_handoff(job.job_id)
                data = json.loads(handoff_path.read_text(encoding="utf-8"))
                self.assertEqual(data["pipeline"], "animation")
                self.assertTrue(data["test_only_not_for_publication"])

                with self.assertRaises(ProductionBlockedError):
                    om.prepare_job(sid)
            finally:
                conn.close()

    def test_piper_missing_model_error(self) -> None:
        piper = PiperAdapter(piper_bin="nonexistent_piper", model_path=Path("/nonexistent/model.onnx"))
        self.assertFalse(piper.is_available())
        with self.assertRaises(PiperError):
            piper.validate_model()

    def test_video_qc_pass_fail_and_approval_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                sid = self._create_approved_script(conn)
                job = OpenMontageAdapter(conn, Path(tmpdir) / "out").prepare_job(sid, is_test_only=True)
                mp4 = Path(tmpdir) / "demo.mp4"
                mp4.write_bytes(b"fake-mp4-bytes")

                # Missing audio -> FAIL -> approval blocked
                qc_fail = VideoQC(
                    conn,
                    probe_fn=lambda _: {"streams": [{"codec_type": "video", "width": 1080, "height": 1920}], "format": {"duration": "62.0"}},
                )
                res_fail = qc_fail.run_qc(job.job_id, mp4, expected_format="short")
                self.assertEqual(res_fail.overall_status, "FAIL")
                with self.assertRaises(ProductionApprovalBlockedError):
                    qc_fail.approve_production(job.job_id)

                # Valid video + audio -> PASS -> approval succeeds
                qc_pass = VideoQC(
                    conn,
                    probe_fn=lambda _: {
                        "streams": [
                            {"codec_type": "video", "width": 1080, "height": 1920},
                            {"codec_type": "audio", "codec_name": "aac"},
                        ],
                        "format": {"duration": "62.0"},
                    },
                )
                res_pass = qc_pass.run_qc(job.job_id, mp4, expected_format="short", expected_narration_sec=62.0)
                self.assertEqual(res_pass.overall_status, "PASS")
                aid = qc_pass.approve_production(job.job_id, reviewer="test")
                self.assertGreater(aid, 0)

                # Truncated video (12.50s) vs narration (31.54s) -> FAIL
                qc_trunc = VideoQC(
                    conn,
                    probe_fn=lambda _: {
                        "streams": [
                            {"codec_type": "video", "width": 1080, "height": 1920},
                            {"codec_type": "audio", "codec_name": "aac"},
                        ],
                        "format": {"duration": "12.50"},
                    },
                )
                res_trunc = qc_trunc.run_qc(job.job_id, mp4, expected_format="short", expected_narration_sec=31.54)
                self.assertEqual(res_trunc.overall_status, "FAIL")

                # 31.57s video vs 31.54s narration -> PASS
                qc_31s = VideoQC(
                    conn,
                    probe_fn=lambda _: {
                        "streams": [
                            {"codec_type": "video", "width": 1080, "height": 1920},
                            {"codec_type": "audio", "codec_name": "aac"},
                        ],
                        "format": {"duration": "31.57"},
                    },
                )
                self.assertEqual(
                    qc_31s.run_qc(job.job_id, mp4, expected_format="short", expected_narration_sec=31.54).overall_status,
                    "PASS",
                )

                # < 15s -> FAIL, > 75s -> FAIL
                for bad_dur in ("14.9", "75.1"):
                    qc_bad = VideoQC(
                        conn,
                        probe_fn=lambda _, d=bad_dur: {
                            "streams": [
                                {"codec_type": "video", "width": 1080, "height": 1920},
                                {"codec_type": "audio", "codec_name": "aac"},
                            ],
                            "format": {"duration": d},
                        },
                    )
                    self.assertEqual(
                        qc_bad.run_qc(job.job_id, mp4, expected_format="short", expected_narration_sec=float(bad_dur)).overall_status,
                        "FAIL",
                    )

                asset_id = AssetManager(conn).register_asset(job.job_id, "mp4", mp4)
                self.assertGreater(asset_id, 0)
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
