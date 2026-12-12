# Script Fact-Checking Rules

1. Every `script_segments` row must link to at least one `evidence_claims` row via `script_claim_links`.
2. Any claim with `evidence_source_id IS NULL` or `verification_status IN ('unsupported', 'conflicting')` blocks approval (`ApprovalBlockedError`).
3. Topics with `readiness_status = 'not_ready'` or 0 source-backed claims cannot enter editorial concepting (`InsufficientResearchError`).
4. Scripts are versioned (`version = 1, 2, ...`); approved scripts are never overwritten.
5. `editorial_approvals` records `(script_id, script_version, decision, reviewer, created_at)` for every approval.
