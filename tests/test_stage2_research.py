"""Stage 2 automated tests for research, sources, topics, dedup, and mock LLM."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from margin_of_safety.research.engine import ResearchEngine
from margin_of_safety.research.llm import MockLLMProvider
from margin_of_safety.sources.base import BaseSourceAdapter, SourceSearchResult
from margin_of_safety.sources.http_client import HttpClient, HttpClientError
from margin_of_safety.sources.nasa_ntrs import NasaNtrsAdapter
from margin_of_safety.sources.ntsb import NtsbAdapter
from margin_of_safety.sources.usgs_pubs import UsgsPubsAdapter
from margin_of_safety.storage.migrations import run_migrations
from margin_of_safety.storage.models import TopicCandidate
from margin_of_safety.topics.backlog import seed_backlog
from margin_of_safety.topics.dedup import check_duplicate
from margin_of_safety.topics.scoring import score_topic


class FakeAdapter(BaseSourceAdapter):
    agency = "NASA"
    name = "Fake NASA"

    def search(self, query: str, limit: int = 5):
        return [
            SourceSearchResult(
                agency="NASA",
                title=f"Investigation Report: {query}",
                url="https://ntrs.nasa.gov/citations/19990000001",
                report_number="19990000001",
                publication_date="1999-11-10",
                abstract="Metric vs imperial unit mismatch caused trajectory error.",
            )
        ]


class TestStage2Research(unittest.TestCase):
    def test_source_parsers(self) -> None:
        nasa = NasaNtrsAdapter.parse_results(
            {"results": [{"id": "123", "title": "Orbiter Report", "distributionDate": "2000-01-01"}]}
        )
        self.assertEqual(len(nasa), 1)
        self.assertEqual(nasa[0].agency, "NASA")

        usgs = UsgsPubsAdapter.parse_results(
            {"records": [{"indexId": "sir2010", "title": "Dam Geology", "publicationYear": 2010}]}
        )
        self.assertEqual(len(usgs), 1)
        self.assertEqual(usgs[0].agency, "USGS")

        ntsb = NtsbAdapter.parse_results(
            {"Results": [{"NtsbNo": "HWY07MH024", "Title": "I-35W Bridge Collapse", "EventDate": "2007-08-01"}]}
        )
        self.assertEqual(len(ntsb), 1)
        self.assertEqual(ntsb[0].agency, "NTSB")

    def test_http_timeout_and_failure(self) -> None:
        client = HttpClient(timeout_sec=0.1, max_retries=0, min_interval_sec=0.0)
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("timeout")):
            with self.assertRaises(HttpClientError):
                client.get("https://example.invalid/test")

    def test_scoring_caps_weak_evidence(self) -> None:
        weak = TopicCandidate(
            topic_id=1,
            title="Weak Topic",
            category="structural",
            engineering_domain="bridges",
            failure_mechanism="unknown",
            source_availability_score=20.0,
            visual_explainability_score=90.0,
            storytelling_score=90.0,
            evergreen_score=90.0,
            novelty_score=90.0,
        )
        self.assertLessEqual(score_topic(weak), 49.0)

    def test_seed_backlog_and_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                seed_file = Path(__file__).resolve().parents[1] / "data" / "seed_topics.yaml"
                count = seed_backlog(conn, seed_file)
                self.assertEqual(count, 30)
                dup = check_duplicate(conn, "Mars Climate Orbiter", "unit_conversion_mismatch", "spacecraft")
                self.assertEqual(dup.status, "exact_duplicate")
                rel = check_duplicate(conn, "Another Bridge", "aeroelastic_flutter", "bridges")
                self.assertEqual(rel.status, "related_warning")
            finally:
                conn.close()

    def test_research_engine_provenance_and_brief(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            conn = run_migrations(Path(tmpdir) / "test.db")
            try:
                seed_file = Path(__file__).resolve().parents[1] / "data" / "seed_topics.yaml"
                seed_backlog(conn, seed_file)
                engine = ResearchEngine(conn, {"fake": FakeAdapter()}, llm=MockLLMProvider())
                brief = engine.run_topic_research(topic_id=1, dry_run=False)
                self.assertEqual(brief.readiness_status, "not_ready")
                self.assertEqual(len(brief.sources), 1)
                claims = conn.execute(
                    "SELECT evidence_source_id, verification_status FROM evidence_claims WHERE topic_id = 1"
                ).fetchall()
                self.assertEqual(len(claims), 1)
                self.assertIsNotNone(claims[0][0])
                self.assertEqual(claims[0][1], "requires_human_review")
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
