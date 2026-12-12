"""Topic backlog seeding and management."""

import json
from pathlib import Path
import sqlite3
from typing import Dict, List

from margin_of_safety.topics.dedup import check_duplicate, slugify


def parse_simple_yaml_list(path: Path) -> List[Dict[str, str]]:
    """Parse a simple YAML list of flat key-value mappings without external dependencies."""
    items: List[Dict[str, str]] = []
    current: Dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            if current:
                items.append(current)
                current = {}
            line = line[2:].strip()
        if ":" in line:
            k, _, v = line.partition(":")
            current[k.strip()] = v.strip().strip('"').strip("'")
    if current:
        items.append(current)
    return items


def seed_backlog(conn: sqlite3.Connection, seed_file: Path) -> int:
    """Seed unverified topic candidates from data/seed_topics.yaml. Returns count inserted."""
    entries = parse_simple_yaml_list(seed_file)
    inserted = 0
    for entry in entries:
        title = entry["title"]
        mech = entry.get("failure_mechanism", "pending_investigation")
        domain = entry.get("engineering_domain", entry.get("category", "general"))
        dedup = check_duplicate(conn, title, mech, domain)
        if dedup.status == "exact_duplicate":
            continue
        year_raw = entry.get("incident_year", "")
        year = int(year_raw) if year_raw.isdigit() else None
        conn.execute(
            """
            INSERT INTO topic_candidates (
                slug, title, category, engineering_domain, failure_mechanism,
                location, incident_year, discovery_source, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'seed_backlog', 'unverified')
            """,
            (
                slugify(title),
                title,
                entry.get("category", "general"),
                domain,
                mech,
                entry.get("location", ""),
                year,
            ),
        )
        inserted += 1
    conn.commit()
    return inserted
