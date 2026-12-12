"""Stage 3 automated tests for editorial, scripting, evaluation, storyboard, and metadata."""

from pathlib import Path
import tempfile
import unittest

from margin_of_safety.editorial.concept import EditorialEngine, InsufficientResearchError
from margin_of_safety.editorial.packager import MetadataPackager
from margin_of_safety.research.llm import LLMError, OllamaLLMProvider
from margin_of_safety.scripting.evaluator import ApprovalBlockedError, ScriptEvaluator
from margin_of_safety.scripting.generator import ScriptGenerator
from margin_of_safety.storage.migrations import run_migrations
from margin_of_safety.storyboard.planner import StoryboardPlanner


class TestStage3Editorial(unittest.TestCase):
    def _seed_synthetic_ready_topic(self, conn) -> int:
        cur = conn.execute(
            """
            INSERT INTO topic_candidates (
                slug, title, category, engineering_domain, failure_mechanism, overall_score, status
            ) VALUES ('synthetic-bridge-test', 'Synthetic Bridge Test', 'structural', 'bridges', 'gusset_plate_buckling', 80.0, 'approved')
            """
        )
        topic_id = int(cur.lastrowid)
        src_cur = conn.execute(
            """
            INSERT INTO research_sources_v2 (
                topic_id, agency, source_title, source_url, copyright_or_license_status
            ) VALUES (?, 'NTSB', 'Synthetic NTSB Report', 'https://example.invalid/ntsb-synthetic', 'public_domain_us_gov')
            """,
            (topic_id,),
        )
        src_id = int(src_cur.lastrowid)
        conn.execute(
            """
            INSERT INTO evidence_claims (
                topic_id, claim_text, evidence_source_id, supporting_excerpt, verification_status, confidence
            ) VALUES (?, 'Undersized gusset plates buckled under load.', ?, 'Synthetic excerpt', 'supported', 0.9)
            """,
            (topic_id, src_id),
        )
        conn.execute(
            """
            INSERT INTO research_briefs (
                topic_id, central_question, system_description, normal_operating_conditions,
                failure_mechanism, readiness_status
            ) VALUES (?, 'Why did the gusset plate buckle?', 'Truss bridge', 'Normal traffic load', 'gusset_plate_buckling', 'ready_for_review')
            """,
            (topic_id,),
        )
        conn.commit()
        return topic_id

    def test_incomplete_research_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                cur = conn.execute(
                    "INSERT INTO topic_candidates (slug, title, category, engineering_domain, failure_mechanism) "
                    "VALUES ('unready-topic', 'Unready Topic', 'structural', 'bridges', 'unknown')"
                )
                conn.commit()
                with self.assertRaises(InsufficientResearchError):
                    EditorialEngine(conn).create_concept(int(cur.lastrowid))
            finally:
                conn.close()

    def test_end_to_end_synthetic_short_and_long_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                tid = self._seed_synthetic_ready_topic(conn)
                gen = ScriptGenerator(conn)
                short_v1 = gen.generate(tid, format_type="short", is_synthetic=True)
                short_v2 = gen.generate(tid, format_type="short", is_synthetic=True)
                self.assertEqual(short_v1.version, 1)
                self.assertEqual(short_v2.version, 2)

                long_v1 = gen.generate(tid, format_type="long", is_synthetic=True)
                self.assertEqual(long_v1.format_type, "long")
                self.assertGreater(long_v1.word_count, short_v1.word_count)

                ev = ScriptEvaluator(conn).evaluate(short_v1.script_id)
                self.assertTrue(ev.factual_pass)
                approval_id = ScriptEvaluator(conn).approve_script(short_v1.script_id, reviewer="test_suite")
                self.assertGreater(approval_id, 0)

                sb = StoryboardPlanner(conn).generate(short_v1.script_id)
                self.assertEqual(sb["aspect_ratio"], "9:16")
                self.assertGreaterEqual(len(sb["scenes"]), 5)

                meta = MetadataPackager(conn).generate(short_v1.script_id)
                self.assertTrue(meta["synthetic_content_disclosure"])
                self.assertEqual(meta["privacyStatus"], "private")
            finally:
                conn.close()

    def test_unsupported_claim_blocks_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                tid = self._seed_synthetic_ready_topic(conn)
                s = ScriptGenerator(conn).generate(tid, format_type="short", is_synthetic=True)
                conn.execute("UPDATE evidence_claims SET verification_status = 'unsupported' WHERE topic_id = ?", (tid,))
                conn.commit()
                with self.assertRaises(ApprovalBlockedError):
                    ScriptEvaluator(conn).approve_script(s.script_id)
            finally:
                conn.close()

    def test_ollama_provider_error_handling(self) -> None:
        provider = OllamaLLMProvider(base_url="http://127.0.0.1:19999", max_retries=0)
        self.assertFalse(provider.is_available(timeout_sec=0.2))
        with self.assertRaises(LLMError):
            provider.generate_json("test", timeout_sec=0.2)


if __name__ == "__main__":
    unittest.main()
