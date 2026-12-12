"""Research engine: source retrieval, claim provenance, scoring, and brief generation."""

import hashlib
import json
import sqlite3
from typing import Dict, List, Optional

from margin_of_safety.research.llm import LLMError, LLMProvider, MockLLMProvider
from margin_of_safety.sources.base import BaseSourceAdapter, SourceSearchResult
from margin_of_safety.storage.models import ResearchBrief, TopicCandidate
from margin_of_safety.topics.scoring import score_topic


class ResearchEngine:
    """Orchestrates primary-source retrieval, claim provenance, and brief creation."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        adapters: Dict[str, BaseSourceAdapter],
        llm: Optional[LLMProvider] = None,
    ) -> None:
        self.conn = conn
        self.adapters = adapters
        self.llm = llm or MockLLMProvider()

    def search_all(self, query: str, limit: int = 5) -> List[SourceSearchResult]:
        results: List[SourceSearchResult] = []
        for key, adapter in self.adapters.items():
            try:
                results.extend(adapter.search(query, limit=limit))
            except Exception as exc:
                self.conn.execute(
                    "INSERT INTO error_logs (module, error_message) VALUES (?, ?)",
                    (f"sources.{key}", str(exc)),
                )
                self.conn.commit()
        return results

    def store_source(self, topic_id: int, item: SourceSearchResult) -> int:
        content_hash = hashlib.sha256(
            f"{item.url}|{item.title}|{item.abstract}".encode("utf-8")
        ).hexdigest()
        self.conn.execute(
            """
            INSERT OR IGNORE INTO research_sources_v2 (
                topic_id, agency, source_title, source_url, source_type,
                report_number, publication_date, content_hash,
                content_extraction_status, copyright_or_license_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                topic_id,
                item.agency,
                item.title,
                item.url,
                item.source_type,
                item.report_number,
                item.publication_date,
                content_hash,
                "abstract_extracted" if item.abstract else "metadata_only",
                item.copyright_or_license_status,
            ),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT source_id FROM research_sources_v2 WHERE topic_id = ? AND source_url = ?",
            (topic_id, item.url),
        ).fetchone()
        return int(row[0])

    def run_topic_research(self, topic_id: int, dry_run: bool = False) -> ResearchBrief:
        row = self.conn.execute(
            "SELECT topic_id, title, category, engineering_domain, failure_mechanism "
            "FROM topic_candidates WHERE topic_id = ?",
            (topic_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Topic ID {topic_id} not found")

        _, title, category, domain, mechanism = row
        found_sources: List[SourceSearchResult] = []
        if not dry_run:
            found_sources = self.search_all(title, limit=3)
            for item in found_sources:
                src_id = self.store_source(topic_id, item)
                if item.abstract:
                    self.conn.execute(
                        """
                        INSERT INTO evidence_claims (
                            topic_id, claim_text, evidence_source_id,
                            supporting_excerpt, verification_status, confidence
                        ) VALUES (?, ?, ?, ?, 'requires_human_review', 0.5)
                        """,
                        (
                            topic_id,
                            f"Primary source abstract from {item.agency}: {item.title}",
                            src_id,
                            item.abstract[:500],
                        ),
                    )
            self.conn.commit()

        source_rows = self.conn.execute(
            "SELECT source_url FROM research_sources_v2 WHERE topic_id = ?",
            (topic_id,),
        ).fetchall()
        source_urls = [r[0] for r in source_rows]
        source_count = len(source_urls)

        candidate = TopicCandidate(
            topic_id=topic_id,
            title=title,
            category=category,
            engineering_domain=domain,
            failure_mechanism=mechanism,
            source_availability_score=min(100.0, source_count * 35.0),
            visual_explainability_score=75.0,
            storytelling_score=75.0,
            evergreen_score=80.0,
            novelty_score=70.0,
        )
        overall = score_topic(candidate)
        readiness = "ready_for_review" if source_count >= 1 and overall >= 50.0 else "not_ready"

        try:
            llm_data = self.llm.generate_json(f"Summarize engineering failure: {title}")
        except LLMError:
            llm_data = MockLLMProvider().generate_json(title)

        brief = ResearchBrief(
            brief_id=None,
            topic_id=topic_id,
            central_question=llm_data.get("central_question", f"Why did {title} fail?"),
            system_description=llm_data.get("system_description", ""),
            normal_operating_conditions=llm_data.get("normal_operating_conditions", ""),
            failure_mechanism=mechanism,
            sequence_of_failure=llm_data.get("sequence_of_failure", []),
            investigator_findings=llm_data.get("investigator_findings", ""),
            corrective_actions=llm_data.get("corrective_actions", ""),
            engineering_lessons=llm_data.get("engineering_lessons", ""),
            unresolved_questions=llm_data.get("unresolved_questions", []),
            sources=source_urls,
            evidence_coverage=min(1.0, source_count / 2.0),
            readiness_status=readiness,
        )

        self.conn.execute(
            """
            INSERT OR REPLACE INTO research_briefs (
                topic_id, central_question, system_description,
                normal_operating_conditions, failure_mechanism,
                sequence_of_failure_json, investigator_findings,
                corrective_actions, engineering_lessons,
                unresolved_questions_json, sources_json,
                evidence_coverage, readiness_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                topic_id,
                brief.central_question,
                brief.system_description,
                brief.normal_operating_conditions,
                brief.failure_mechanism,
                json.dumps(brief.sequence_of_failure),
                brief.investigator_findings,
                brief.corrective_actions,
                brief.engineering_lessons,
                json.dumps(brief.unresolved_questions),
                json.dumps(brief.sources),
                brief.evidence_coverage,
                brief.readiness_status,
            ),
        )
        self.conn.execute(
            "UPDATE topic_candidates SET overall_score = ?, source_availability_score = ?, "
            "updated_at = datetime('now') WHERE topic_id = ?",
            (overall, candidate.source_availability_score, topic_id),
        )
        self.conn.commit()
        return brief
