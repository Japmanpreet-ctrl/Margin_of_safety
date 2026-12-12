"""Editorial intelligence: converts ResearchBrief into ContentConcept."""

from dataclasses import dataclass
import json
import sqlite3
from typing import List


class InsufficientResearchError(Exception):
    """Raised when a topic lacks sufficient primary evidence for editorial production."""


@dataclass
class ContentConcept:
    concept_id: int
    topic_id: int
    working_title: str
    central_question: str
    key_engineering_mechanism: str
    required_evidence_claims: List[int]
    format: str
    editorial_score: float
    status: str


class EditorialEngine:
    """Evaluates research readiness and produces editorial ContentConcepts."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def create_concept(self, topic_id: int, fmt: str = "short") -> ContentConcept:
        topic = self.conn.execute(
            "SELECT title, failure_mechanism, overall_score FROM topic_candidates WHERE topic_id = ?",
            (topic_id,),
        ).fetchone()
        if not topic:
            raise ValueError(f"Topic ID {topic_id} not found")
        title, mechanism, overall_score = topic

        brief = self.conn.execute(
            "SELECT central_question, readiness_status FROM research_briefs WHERE topic_id = ?",
            (topic_id,),
        ).fetchone()
        if not brief or brief[1] == "not_ready":
            raise InsufficientResearchError(
                f"Topic {topic_id} ('{title}') is not ready for editorial concepting: "
                "primary-source research brief is missing or marked not_ready."
            )

        claims = self.conn.execute(
            "SELECT claim_id FROM evidence_claims WHERE topic_id = ? AND evidence_source_id IS NOT NULL",
            (topic_id,),
        ).fetchall()
        claim_ids = [int(c[0]) for c in claims]
        if not claim_ids:
            raise InsufficientResearchError(
                f"Topic {topic_id} ('{title}') has 0 source-backed evidence claims."
            )

        central_q = brief[0]
        cur = self.conn.execute(
            """
            INSERT INTO content_concepts (
                topic_id, working_title, central_question, audience_interest,
                unique_angle, key_engineering_mechanism, narrative_promise,
                required_evidence_claims_json, planned_visual_explanations_json,
                format, editorial_score, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'concept_draft')
            """,
            (
                topic_id,
                f"{title}: {mechanism.replace('_', ' ').title()}",
                central_q,
                "Forensic engineering root-cause analysis",
                "Blueprint-style failure propagation and redesign",
                mechanism,
                "Explain the exact failure mechanism and the engineering lesson that followed.",
                json.dumps(claim_ids),
                json.dumps(["Blueprint overview", "Normal load path (cyan)", "Failure point (red)", "Redesign"]),
                fmt,
                float(overall_score),
            ),
        )
        self.conn.commit()
        return ContentConcept(
            concept_id=int(cur.lastrowid),
            topic_id=topic_id,
            working_title=f"{title}: {mechanism.replace('_', ' ').title()}",
            central_question=central_q,
            key_engineering_mechanism=mechanism,
            required_evidence_claims=claim_ids,
            format=fmt,
            editorial_score=float(overall_score),
            status="concept_draft",
        )
