"""Deterministic 100-point topic scoring model."""

from margin_of_safety.storage.models import TopicCandidate

WEIGHTS = {
    "source_availability": 0.30,
    "visual_explainability": 0.25,
    "storytelling": 0.20,
    "evergreen": 0.15,
    "novelty": 0.10,
}


def score_topic(candidate: TopicCandidate) -> float:
    """Compute deterministic 0-100 score.

    Topics with weak primary evidence (source_availability_score < 40)
    are capped below 50.0 so they cannot be marked ready for scripting.
    """
    raw = (
        candidate.source_availability_score * WEIGHTS["source_availability"]
        + candidate.visual_explainability_score * WEIGHTS["visual_explainability"]
        + candidate.storytelling_score * WEIGHTS["storytelling"]
        + candidate.evergreen_score * WEIGHTS["evergreen"]
        + candidate.novelty_score * WEIGHTS["novelty"]
    )
    if candidate.source_availability_score < 40.0:
        raw = min(raw, 49.0)
    candidate.overall_score = round(max(0.0, min(100.0, raw)), 2)
    return candidate.overall_score
