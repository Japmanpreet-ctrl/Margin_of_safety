# Research Data Model (Stage 2)

Implemented in `src/margin_of_safety/storage/migrations.py` (Migration v1) and `src/margin_of_safety/storage/models.py`:

- `topic_candidates`: Stores `slug` (UNIQUE), `title`, `category`, `engineering_domain`, `failure_mechanism`, `location`, `incident_year`, `alternate_names_json`, 5 sub-scores + `overall_score`, and `status` (`unverified` by default).
- `research_sources_v2`: Stores `topic_id`, `agency`, `source_title`, `source_url`, `report_number`, `publication_date`, `content_hash`, `content_extraction_status`, and `copyright_or_license_status`.
- `evidence_claims`: Stores `topic_id`, `claim_text`, `evidence_source_id` (FK), `supporting_excerpt`, `verification_status`, and `confidence`.
- `research_briefs`: Stores structured 10-point brief fields, `sources_json`, `evidence_coverage`, and `readiness_status`.
