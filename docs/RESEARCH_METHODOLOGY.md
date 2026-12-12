# Research Methodology & Fact-Checking Rules

1. **Primary Sources First:** Prefer official investigation reports (NASA NTRS, NTSB, USGS, NIST, CSB) over secondary summaries.
2. **Claim Provenance:** Every `EvidenceClaim` in SQLite must link to `evidence_source_id` (`research_sources_v2.source_id`) and store a `supporting_excerpt`.
3. **Verification States:** `supported`, `partially_supported`, `conflicting`, `unsupported`, `requires_human_review`.
4. **No LLM Hallucination Promotion:** Machine-generated summaries (via `MockLLMProvider` or future `OllamaLLMProvider`) are marked pending verification and never auto-promoted to `supported`.
5. **100-Point Deterministic Scoring:**
   - Source Availability: 30%
   - Visual Explainability: 25%
   - Storytelling Potential: 20%
   - Evergreen Value: 15%
   - Novelty: 10%
   - *Rule:* If `source_availability_score < 40`, `overall_score` is capped at `49.0` and `readiness_status` remains `not_ready`.
