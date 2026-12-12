"""Versioned SQLite migrations for Margin of Safety Agent."""

from pathlib import Path
import sqlite3
from typing import List, Tuple

from margin_of_safety.storage.database import init_db

MIGRATIONS: List[Tuple[int, str, str]] = [
    (
        1,
        "add_stage2_research_tables",
        """
        CREATE TABLE IF NOT EXISTS topic_candidates (
            topic_id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            engineering_domain TEXT NOT NULL,
            failure_mechanism TEXT NOT NULL,
            location TEXT NOT NULL DEFAULT '',
            incident_year INTEGER,
            short_summary TEXT NOT NULL DEFAULT '',
            discovery_source TEXT NOT NULL DEFAULT 'manual',
            alternate_names_json TEXT NOT NULL DEFAULT '[]',
            novelty_score REAL NOT NULL DEFAULT 0.0,
            source_availability_score REAL NOT NULL DEFAULT 0.0,
            visual_explainability_score REAL NOT NULL DEFAULT 0.0,
            storytelling_score REAL NOT NULL DEFAULT 0.0,
            evergreen_score REAL NOT NULL DEFAULT 0.0,
            overall_score REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL DEFAULT 'unverified',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS research_sources_v2 (
            source_id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            agency TEXT NOT NULL,
            source_title TEXT NOT NULL,
            source_url TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'primary_report',
            report_number TEXT NOT NULL DEFAULT '',
            publication_date TEXT NOT NULL DEFAULT '',
            retrieved_at TEXT NOT NULL DEFAULT (datetime('now')),
            content_hash TEXT NOT NULL DEFAULT '',
            local_path TEXT NOT NULL DEFAULT '',
            content_extraction_status TEXT NOT NULL DEFAULT 'pending',
            copyright_or_license_status TEXT NOT NULL DEFAULT 'unknown',
            notes TEXT NOT NULL DEFAULT '',
            UNIQUE(topic_id, source_url),
            FOREIGN KEY (topic_id) REFERENCES topic_candidates(topic_id)
        );

        CREATE TABLE IF NOT EXISTS evidence_claims (
            claim_id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            claim_text TEXT NOT NULL,
            evidence_source_id INTEGER,
            supporting_excerpt TEXT NOT NULL DEFAULT '',
            page_number TEXT NOT NULL DEFAULT '',
            section_heading TEXT NOT NULL DEFAULT '',
            verification_status TEXT NOT NULL DEFAULT 'requires_human_review',
            confidence REAL NOT NULL DEFAULT 0.0,
            reviewer_notes TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (topic_id) REFERENCES topic_candidates(topic_id),
            FOREIGN KEY (evidence_source_id) REFERENCES research_sources_v2(source_id)
        );

        CREATE TABLE IF NOT EXISTS research_briefs (
            brief_id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL UNIQUE,
            central_question TEXT NOT NULL,
            system_description TEXT NOT NULL,
            normal_operating_conditions TEXT NOT NULL,
            failure_mechanism TEXT NOT NULL,
            sequence_of_failure_json TEXT NOT NULL DEFAULT '[]',
            investigator_findings TEXT NOT NULL DEFAULT '',
            corrective_actions TEXT NOT NULL DEFAULT '',
            engineering_lessons TEXT NOT NULL DEFAULT '',
            unresolved_questions_json TEXT NOT NULL DEFAULT '[]',
            sources_json TEXT NOT NULL DEFAULT '[]',
            evidence_coverage REAL NOT NULL DEFAULT 0.0,
            readiness_status TEXT NOT NULL DEFAULT 'not_ready',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (topic_id) REFERENCES topic_candidates(topic_id)
        );
        """,
    ),
    (
        2,
        "add_stage3_editorial_scripting_storyboard_tables",
        """
        CREATE TABLE IF NOT EXISTS content_concepts (
            concept_id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            working_title TEXT NOT NULL,
            central_question TEXT NOT NULL,
            audience_interest TEXT NOT NULL DEFAULT '',
            unique_angle TEXT NOT NULL DEFAULT '',
            key_engineering_mechanism TEXT NOT NULL,
            narrative_promise TEXT NOT NULL DEFAULT '',
            required_evidence_claims_json TEXT NOT NULL DEFAULT '[]',
            potential_misconceptions_json TEXT NOT NULL DEFAULT '[]',
            planned_visual_explanations_json TEXT NOT NULL DEFAULT '[]',
            format TEXT NOT NULL DEFAULT 'short',
            editorial_score REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL DEFAULT 'concept_draft',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (topic_id) REFERENCES topic_candidates(topic_id)
        );

        CREATE TABLE IF NOT EXISTS scripts_v2 (
            script_id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic_id INTEGER NOT NULL,
            concept_id INTEGER,
            version INTEGER NOT NULL DEFAULT 1,
            format_type TEXT NOT NULL,
            primary_title TEXT NOT NULL,
            alternative_titles_json TEXT NOT NULL DEFAULT '[]',
            hook_alternatives_json TEXT NOT NULL DEFAULT '[]',
            full_narration TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            estimated_duration_sec REAL NOT NULL DEFAULT 0.0,
            pronunciation_notes_json TEXT NOT NULL DEFAULT '{}',
            closing_line TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'script_draft',
            is_synthetic INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (topic_id) REFERENCES topic_candidates(topic_id),
            FOREIGN KEY (concept_id) REFERENCES content_concepts(concept_id)
        );

        CREATE TABLE IF NOT EXISTS script_segments (
            segment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER NOT NULL,
            segment_order INTEGER NOT NULL,
            section_name TEXT NOT NULL,
            narration_text TEXT NOT NULL,
            caption_text TEXT NOT NULL DEFAULT '',
            spoken_emphasis TEXT NOT NULL DEFAULT '',
            verification_status TEXT NOT NULL DEFAULT 'requires_human_review',
            caveat TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );

        CREATE TABLE IF NOT EXISTS script_claim_links (
            link_id INTEGER PRIMARY KEY AUTOINCREMENT,
            segment_id INTEGER NOT NULL,
            claim_id INTEGER NOT NULL,
            source_id INTEGER,
            FOREIGN KEY (segment_id) REFERENCES script_segments(segment_id),
            FOREIGN KEY (claim_id) REFERENCES evidence_claims(claim_id),
            FOREIGN KEY (source_id) REFERENCES research_sources_v2(source_id)
        );

        CREATE TABLE IF NOT EXISTS storyboards (
            storyboard_id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER NOT NULL,
            aspect_ratio TEXT NOT NULL,
            total_duration_sec REAL NOT NULL DEFAULT 0.0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );

        CREATE TABLE IF NOT EXISTS storyboard_scenes (
            scene_id INTEGER PRIMARY KEY AUTOINCREMENT,
            storyboard_id INTEGER NOT NULL,
            scene_order INTEGER NOT NULL,
            scene_type TEXT NOT NULL,
            estimated_duration REAL NOT NULL,
            narration_segment_id INTEGER,
            visual_objective TEXT NOT NULL,
            visual_description TEXT NOT NULL,
            diagram_elements_json TEXT NOT NULL DEFAULT '[]',
            labels_json TEXT NOT NULL DEFAULT '[]',
            measurements_json TEXT NOT NULL DEFAULT '[]',
            highlighted_failure_point TEXT NOT NULL DEFAULT '',
            evidence_claim_ids_json TEXT NOT NULL DEFAULT '[]',
            aspect_ratio TEXT NOT NULL,
            FOREIGN KEY (storyboard_id) REFERENCES storyboards(storyboard_id)
        );

        CREATE TABLE IF NOT EXISTS script_evaluations (
            evaluation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER NOT NULL,
            overall_score REAL NOT NULL,
            factual_pass INTEGER NOT NULL DEFAULT 0,
            flags_json TEXT NOT NULL DEFAULT '[]',
            explanation TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );

        CREATE TABLE IF NOT EXISTS editorial_approvals (
            approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER NOT NULL,
            script_version INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reviewer TEXT NOT NULL DEFAULT 'human',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );

        CREATE TABLE IF NOT EXISTS publishing_metadata (
            metadata_id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER NOT NULL UNIQUE,
            metadata_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );
        """,
    ),
    (
        3,
        "add_stage4_production_and_qc_tables",
        """
        CREATE TABLE IF NOT EXISTS production_jobs (
            job_id INTEGER PRIMARY KEY AUTOINCREMENT,
            script_id INTEGER NOT NULL UNIQUE,
            script_version INTEGER NOT NULL,
            storyboard_id INTEGER,
            openmontage_project_path TEXT NOT NULL DEFAULT '',
            pipeline_name TEXT NOT NULL DEFAULT 'animation',
            rendering_engine TEXT NOT NULL DEFAULT 'remotion',
            narration_model TEXT NOT NULL DEFAULT 'en_US-lessac-medium',
            status TEXT NOT NULL DEFAULT 'prepared',
            is_test_only INTEGER NOT NULL DEFAULT 0,
            error_message TEXT NOT NULL DEFAULT '',
            retry_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );

        CREATE TABLE IF NOT EXISTS production_assets (
            asset_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            asset_type TEXT NOT NULL,
            file_path TEXT NOT NULL,
            license_status TEXT NOT NULL DEFAULT 'local_generated',
            sha256_hash TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (job_id) REFERENCES production_jobs(job_id)
        );

        CREATE TABLE IF NOT EXISTS narration_assets (
            narration_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            voice_model TEXT NOT NULL,
            wav_path TEXT NOT NULL,
            duration_sec REAL NOT NULL DEFAULT 0.0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (job_id) REFERENCES production_jobs(job_id)
        );

        CREATE TABLE IF NOT EXISTS render_artifacts (
            artifact_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            mp4_path TEXT NOT NULL,
            video_hash TEXT NOT NULL DEFAULT '',
            duration_sec REAL NOT NULL DEFAULT 0.0,
            resolution TEXT NOT NULL DEFAULT '',
            fps REAL NOT NULL DEFAULT 30.0,
            render_time_sec REAL NOT NULL DEFAULT 0.0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (job_id) REFERENCES production_jobs(job_id)
        );

        CREATE TABLE IF NOT EXISTS video_qc_reports (
            qc_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            overall_status TEXT NOT NULL,
            checks_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (job_id) REFERENCES production_jobs(job_id)
        );

        CREATE TABLE IF NOT EXISTS production_approvals (
            approval_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reviewer TEXT NOT NULL DEFAULT 'human',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (job_id) REFERENCES production_jobs(job_id)
        );
        """,
    ),
    (
        4,
        "add_stage5_publishing_and_scheduler_tables",
        """
        CREATE TABLE IF NOT EXISTS publishing_records (
            publish_id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL UNIQUE,
            script_id INTEGER NOT NULL,
            video_path TEXT NOT NULL,
            video_checksum TEXT NOT NULL,
            metadata_version INTEGER NOT NULL DEFAULT 1,
            lifecycle_state TEXT NOT NULL DEFAULT 'HUMAN_REVIEW_PENDING',
            privacy_status TEXT NOT NULL DEFAULT 'private',
            youtube_video_id TEXT DEFAULT '',
            error_message TEXT DEFAULT '',
            retry_count INTEGER NOT NULL DEFAULT 0,
            approved_at TEXT,
            uploaded_at TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (job_id) REFERENCES production_jobs(job_id),
            FOREIGN KEY (script_id) REFERENCES scripts_v2(script_id)
        );

        CREATE TABLE IF NOT EXISTS daily_runs (
            run_id INTEGER PRIMARY KEY AUTOINCREMENT,
            timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
            status TEXT NOT NULL DEFAULT 'started',
            topics_processed INTEGER NOT NULL DEFAULT 0,
            error_message TEXT DEFAULT '',
            started_at TEXT NOT NULL DEFAULT (datetime('now')),
            finished_at TEXT
        );
        """,
    ),
]


def run_migrations(db_path: Path) -> sqlite3.Connection:
    """Initialize Stage 1 schema and apply any pending Stage 2+ migrations."""
    conn = init_db(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """
    )
    applied = {
        row[0] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
    }
    for version, name, sql in MIGRATIONS:
        if version not in applied:
            conn.executescript(sql)
            conn.execute(
                "INSERT INTO schema_migrations (version, name) VALUES (?, ?)",
                (version, name),
            )
            conn.commit()
    return conn
