"""Deterministic topic deduplication against SQLite."""

from dataclasses import dataclass
import json
import re
import sqlite3
from typing import List, Optional


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass
class DedupResult:
    status: str  # "unique" | "exact_duplicate" | "related_warning"
    matched_topic_id: Optional[int] = None
    matched_title: str = ""
    reason: str = ""


def check_duplicate(
    conn: sqlite3.Connection,
    title: str,
    failure_mechanism: str,
    engineering_domain: str,
    alternate_names: Optional[List[str]] = None,
) -> DedupResult:
    """Check if a candidate is an exact duplicate or related to an existing topic."""
    target_slug = slugify(title)
    alt_slugs = {slugify(a) for a in (alternate_names or []) if a.strip()}

    rows = conn.execute(
        "SELECT topic_id, slug, title, failure_mechanism, engineering_domain, alternate_names_json "
        "FROM topic_candidates"
    ).fetchall()

    for topic_id, slug, existing_title, mech, domain, alt_json in rows:
        existing_alts = {slugify(a) for a in json.loads(alt_json or "[]")}
        if target_slug == slug or target_slug in existing_alts or slug in alt_slugs:
            return DedupResult(
                status="exact_duplicate",
                matched_topic_id=topic_id,
                matched_title=existing_title,
                reason=f"Matches existing topic '{existing_title}' (slug={slug})",
            )

    for topic_id, slug, existing_title, mech, domain, _ in rows:
        if (
            failure_mechanism
            and mech.lower() == failure_mechanism.lower()
            and domain.lower() == engineering_domain.lower()
        ):
            return DedupResult(
                status="related_warning",
                matched_topic_id=topic_id,
                matched_title=existing_title,
                reason=f"Shares failure mechanism '{mech}' in '{domain}' with '{existing_title}'",
            )

    return DedupResult(status="unique")
