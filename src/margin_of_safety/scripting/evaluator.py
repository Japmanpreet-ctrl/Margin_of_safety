"""Deterministic script evaluation, factual traceability, and approval gates."""

from dataclasses import dataclass
import json
import sqlite3
from typing import List


class ApprovalBlockedError(Exception):
    """Raised when a script fails factual readiness gates and cannot be approved."""


@dataclass
class EvaluationResult:
    script_id: int
    overall_score: float
    factual_pass: bool
    flags: List[str]
    explanation: str


class ScriptEvaluator:
    """Evaluates script factual provenance, pacing, and readiness."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def evaluate(self, script_id: int) -> EvaluationResult:
        row = self.conn.execute(
            "SELECT format_type, word_count FROM scripts_v2 WHERE script_id = ?",
            (script_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Script ID {script_id} not found")
        fmt, word_count = row

        segments = self.conn.execute(
            "SELECT segment_id, section_name FROM script_segments WHERE script_id = ?",
            (script_id,),
        ).fetchall()

        flags: List[str] = []
        for seg_id, sec_name in segments:
            links = self.conn.execute(
                """
                SELECT ec.claim_id, ec.evidence_source_id, ec.verification_status
                FROM script_claim_links scl
                JOIN evidence_claims ec ON scl.claim_id = ec.claim_id
                WHERE scl.segment_id = ?
                """,
                (seg_id,),
            ).fetchall()
            if not links:
                flags.append(f"missing_claim_reference:{sec_name}")
            for cid, src_id, vstatus in links:
                if src_id is None:
                    flags.append(f"claim_missing_source:{cid}")
                if vstatus in {"unsupported", "conflicting"}:
                    flags.append(f"claim_{vstatus}:{cid}")

        factual_pass = len(flags) == 0
        score = 85.0 if factual_pass else max(0.0, 50.0 - 15.0 * len(flags))
        if fmt == "short" and word_count < 30:
            flags.append("short_word_count_low")
            score = min(score, 65.0)

        explanation = (
            "All segments linked to source-backed claims."
            if factual_pass
            else f"Factual readiness failed: {', '.join(flags)}"
        )

        self.conn.execute(
            """
            INSERT INTO script_evaluations (
                script_id, overall_score, factual_pass, flags_json, explanation
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (script_id, score, 1 if factual_pass else 0, json.dumps(flags), explanation),
        )
        new_status = "editorial_review_required" if factual_pass else "factual_review_required"
        self.conn.execute(
            "UPDATE scripts_v2 SET status = ? WHERE script_id = ?",
            (new_status, script_id),
        )
        self.conn.commit()
        return EvaluationResult(
            script_id=script_id,
            overall_score=score,
            factual_pass=factual_pass,
            flags=flags,
            explanation=explanation,
        )

    def approve_script(self, script_id: int, reviewer: str = "human", notes: str = "") -> int:
        ev = self.evaluate(script_id)
        if not ev.factual_pass:
            raise ApprovalBlockedError(ev.explanation)

        ver_row = self.conn.execute(
            "SELECT version FROM scripts_v2 WHERE script_id = ?", (script_id,)
        ).fetchone()
        version = int(ver_row[0])

        cur = self.conn.execute(
            """
            INSERT INTO editorial_approvals (script_id, script_version, decision, reviewer, notes)
            VALUES (?, ?, 'approved', ?, ?)
            """,
            (script_id, version, reviewer, notes),
        )
        self.conn.execute(
            "UPDATE scripts_v2 SET status = 'approved' WHERE script_id = ?",
            (script_id,),
        )
        self.conn.commit()
        return int(cur.lastrowid)
