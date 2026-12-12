"""Short-form (60-75s) and Long-form (8-12m) documentary script generator."""

from dataclasses import dataclass
import json
import sqlite3
from typing import Dict, List, Optional

from margin_of_safety.editorial.concept import EditorialEngine, InsufficientResearchError
from margin_of_safety.research.llm import LLMProvider, MockLLMProvider


@dataclass
class GeneratedScript:
    script_id: int
    topic_id: int
    version: int
    format_type: str
    primary_title: str
    word_count: int
    estimated_duration_sec: float
    status: str
    is_synthetic: bool


class ScriptGenerator:
    """Generates versioned, claim-linked documentary scripts."""

    WORDS_PER_SECOND = 2.25  # ~135 WPM calm documentary pacing

    def __init__(self, conn: sqlite3.Connection, llm: Optional[LLMProvider] = None) -> None:
        self.conn = conn
        self.llm = llm or MockLLMProvider()

    def _next_version(self, topic_id: int, format_type: str) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(MAX(version), 0) FROM scripts_v2 WHERE topic_id = ? AND format_type = ?",
            (topic_id, format_type),
        ).fetchone()
        return int(row[0]) + 1

    def generate(
        self,
        topic_id: int,
        format_type: str = "short",
        is_synthetic: bool = False,
    ) -> GeneratedScript:
        if format_type not in {"short", "long"}:
            raise ValueError("format_type must be 'short' or 'long'")

        concept = EditorialEngine(self.conn).create_concept(topic_id, fmt=format_type)
        claims = self.conn.execute(
            "SELECT claim_id, claim_text, evidence_source_id, verification_status "
            "FROM evidence_claims WHERE topic_id = ?",
            (topic_id,),
        ).fetchall()
        if not claims:
            raise InsufficientResearchError(f"No evidence claims for topic_id={topic_id}")

        primary_claim_id, primary_claim_text, primary_source_id, _ = claims[0]
        version = self._next_version(topic_id, format_type)

        if format_type == "short":
            sections = [
                ("anomaly_hook", f"An engineering anomaly triggered a critical failure: {concept.working_title}."),
                ("normal_system", f"Under normal operating conditions, the system was designed to carry loads safely."),
                ("hidden_failure_mechanism", f"Investigators traced the failure to {concept.key_engineering_mechanism.replace('_', ' ')}. {primary_claim_text}"),
                ("failure_sequence", "Once that threshold was crossed, the failure propagated rapidly through the primary load path."),
                ("engineering_lesson", "The resulting investigation rewrote the design margin so the same failure mode could not repeat."),
            ]
        else:
            sections = [
                ("cold_open", f"Every failure rewrites the blueprint. In {concept.working_title}, a hidden margin disappeared."),
                ("system_introduction", "To understand why it failed, we first have to examine what the system was built to do."),
                ("engineering_context", "Designers worked within the engineering standards and assumptions of the era."),
                ("normal_operating_principle", "In ordinary service, loads and stresses remained well within the cyan operating envelope."),
                ("design_assumptions", "However, a critical assumption about off-nominal behavior went unverified."),
                ("first_signs_of_failure", "Early warning signs appeared before the final event, though their significance was missed."),
                ("technical_failure_mechanism", f"The core mechanism was {concept.key_engineering_mechanism.replace('_', ' ')}. {primary_claim_text}"),
                ("investigation_findings", "Official investigators reconstructed the sequence from physical evidence and telemetry."),
                ("corrective_actions_and_redesign", "Following the report, engineers introduced strict redesigns and verification gates."),
                ("closing_reflection", "The margin of safety is never static; it is earned through forensic investigation."),
            ]

        full_narration = "\n\n".join(text for _, text in sections)
        word_count = len(full_narration.split())
        est_duration = round(word_count / self.WORDS_PER_SECOND, 1)

        cur = self.conn.execute(
            """
            INSERT INTO scripts_v2 (
                topic_id, concept_id, version, format_type, primary_title,
                alternative_titles_json, hook_alternatives_json, full_narration,
                word_count, estimated_duration_sec, pronunciation_notes_json,
                closing_line, status, is_synthetic
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'script_draft', ?)
            """,
            (
                topic_id,
                concept.concept_id,
                version,
                format_type,
                concept.working_title,
                json.dumps([f"Why {concept.working_title} Failed", f"Inside {concept.working_title}"]),
                json.dumps([sections[0][1]]),
                full_narration,
                word_count,
                est_duration,
                json.dumps({}),
                sections[-1][1],
                1 if is_synthetic else 0,
            ),
        )
        script_id = int(cur.lastrowid)

        for idx, (sec_name, text) in enumerate(sections, start=1):
            seg_cur = self.conn.execute(
                """
                INSERT INTO script_segments (
                    script_id, segment_order, section_name, narration_text,
                    caption_text, verification_status
                ) VALUES (?, ?, ?, ?, ?, 'requires_human_review')
                """,
                (script_id, idx, sec_name, text, text),
            )
            seg_id = int(seg_cur.lastrowid)
            self.conn.execute(
                "INSERT INTO script_claim_links (segment_id, claim_id, source_id) VALUES (?, ?, ?)",
                (seg_id, primary_claim_id, primary_source_id),
            )

        self.conn.commit()
        return GeneratedScript(
            script_id=script_id,
            topic_id=topic_id,
            version=version,
            format_type=format_type,
            primary_title=concept.working_title,
            word_count=word_count,
            estimated_duration_sec=est_duration,
            status="script_draft",
            is_synthetic=is_synthetic,
        )
