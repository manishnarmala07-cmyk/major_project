"""Normalize and combine detector findings without losing their provenance."""

from dataclasses import dataclass
from typing import Iterable

from detectors.base import DetectionResult


@dataclass(frozen=True)
class RiskAssessment:
    score: float
    triggered: bool
    findings: tuple[DetectionResult, ...]
    threshold: float
    reason: str


class RiskEngine:
    """Combine normalized [0, 1] detector scores with a noisy-OR rule.

    Scores are operational risk scores, not calibrated probabilities. The
    detector-level results remain available for explanation and evaluation.
    """

    def assess(self, findings: Iterable[DetectionResult], threshold: float) -> RiskAssessment:
        items = tuple(findings)
        remaining = 1.0
        for item in items:
            remaining *= 1.0 - max(0.0, min(1.0, item.score))
        score = round(1.0 - remaining, 3)
        triggered = score > 0.0 and score >= threshold
        names = ", ".join(dict.fromkeys(item.detector for item in items if item.score > 0))
        return RiskAssessment(score, triggered, items, threshold,
                              f"threshold exceeded by {names}" if triggered else "below threshold")
