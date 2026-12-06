"""Shared detector contract used by every middleware hook."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DetectionResult:
    detector: str
    stage: str
    score: float
    triggered: bool
    evidence: list[str] = field(default_factory=list)
    raw_score: float | None = None
    detector_version: str = "heuristic-v1"
    latency_ms: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.score = max(0.0, min(1.0, float(self.score)))
        if self.raw_score is None:
            self.raw_score = self.score


class Detector(ABC):
    name: str
    stage: str

    @abstractmethod
    def detect(self, text: str, **ctx) -> DetectionResult:
        """Score text for a threat relevant to this detector and stage."""
        raise NotImplementedError


if __name__ == "__main__":
    class ExampleDetector(Detector):
        name = "example"
        stage = "input"

        def detect(self, text: str, **ctx) -> DetectionResult:
            return DetectionResult(self.name, self.stage, 0.0, False)

    result = ExampleDetector().detect("ordinary text")
    assert result.detector == "example" and result.stage == "input"
    assert 0.0 <= result.score <= 1.0 and not result.triggered
    print("Detector contract self-test passed")
