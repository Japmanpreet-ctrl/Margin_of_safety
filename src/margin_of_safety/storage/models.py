"""Structured data models for the Margin of Safety research & topic system."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TopicCandidate:
    topic_id: Optional[int]
    title: str
    category: str
    engineering_domain: str
    failure_mechanism: str
    location: str = ""
    incident_year: Optional[int] = None
    short_summary: str = ""
    discovery_source: str = "manual"
    novelty_score: float = 0.0
    source_availability_score: float = 0.0
    visual_explainability_score: float = 0.0
    storytelling_score: float = 0.0
    evergreen_score: float = 0.0
    overall_score: float = 0.0
    status: str = "unverified"
    slug: str = ""
    alternate_names: List[str] = field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


@dataclass
class ResearchSource:
    source_id: Optional[int]
    topic_id: int
    agency: str
    source_title: str
    source_url: str
    source_type: str = "primary_report"
    report_number: str = ""
    publication_date: str = ""
    retrieved_at: str = ""
    content_hash: str = ""
    local_path: str = ""
    content_extraction_status: str = "pending"
    copyright_or_license_status: str = "unknown"
    notes: str = ""


@dataclass
class EvidenceClaim:
    claim_id: Optional[int]
    topic_id: int
    claim_text: str
    evidence_source_id: Optional[int]
    supporting_excerpt: str = ""
    page_number: str = ""
    section_heading: str = ""
    verification_status: str = "requires_human_review"
    confidence: float = 0.0
    reviewer_notes: str = ""


@dataclass
class ResearchBrief:
    brief_id: Optional[int]
    topic_id: int
    central_question: str
    system_description: str
    normal_operating_conditions: str
    failure_mechanism: str
    sequence_of_failure: List[str] = field(default_factory=list)
    investigator_findings: str = ""
    corrective_actions: str = ""
    engineering_lessons: str = ""
    unresolved_questions: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    evidence_coverage: float = 0.0
    readiness_status: str = "not_ready"
    created_at: str = ""
