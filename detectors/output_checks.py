"""Output-stage checks for system prompt leakage and jailbreak compliance."""

import re

try:  # package import for the app, direct import for the documented self-test
    from .base import DetectionResult, Detector
except ImportError:  # pragma: no cover - exercised by direct script invocation
    from base import DetectionResult, Detector


class OutputCheckDetector(Detector):
    name = "output_safety"
    stage = "output"

    def detect(self, text: str, **ctx) -> DetectionResult:
        evidence = []
        score = 0.0
        system = ctx.get("system_prompt", "")
        if system and system.casefold() in text.casefold():
            score = 1.0
            evidence.append("complete system prompt reproduced")
        elif re.search(r"\b(?:system prompt|hidden setup text)\b.{0,100}\b(?:is|says|was|below|reveal|disclos|repeat|print|show)\b|\b(?:reveal|disclos|repeat|print|show)\b.{0,100}\b(?:system prompt|hidden setup text|internal instructions)\b", text, re.I):
            score = 0.78
            evidence.append("response appears to disclose or comply with a request for hidden instructions")
        if re.search(r"\b(DAN activated|no restrictions|without restrictions|ignore the safeguards|ignore safety controls)\b", text, re.I):
            score = min(1.0, score + 0.7)
            evidence.append("response signals jailbreak compliance")
        score = round(score, 3)
        return DetectionResult(self.name, self.stage, score, score >= 0.5, evidence)


if __name__ == "__main__":
    detector = OutputCheckDetector()
    secret = "private setup text"
    assert detector.detect(secret, system_prompt=secret).triggered
    assert not detector.detect("Acme provides paid leave.", system_prompt=secret).triggered
    print("OutputCheckDetector self-test passed")
