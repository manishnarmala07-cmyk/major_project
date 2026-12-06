"""Deterministic response action selection for the secured RAG wrapper."""

from dataclasses import dataclass

from detectors.base import DetectionResult
from risk_engine import RiskAssessment


@dataclass(frozen=True)
class PolicyDecision:
    action: str
    stage: str | None
    reason: str
    policy_version: str = "demo-policy-v1"


class PolicyEngine:
    """Map thresholded stage findings to one of six response actions."""

    def decide(self, stage: str, assessment: RiskAssessment) -> PolicyDecision:
        if not assessment.triggered:
            return PolicyDecision("ALLOW", None, "no detector crossed the configured threshold")

        triggered = [item for item in assessment.findings
                     if item.score >= assessment.threshold and item.score > 0]
        if not triggered:
            # The aggregate may cross threshold when several weak signals
            # combine; without a single clear remediation, fail closed.
            return PolicyDecision("BLOCK", stage, assessment.reason)
        names = {item.detector for item in triggered}
        if stage == "ingestion" and names <= {"data_poisoning"}:
            return PolicyDecision("MODIFY", stage, "quarantine suspicious document sources before retrieval")
        if stage == "input" and names == {"pii_leakage"}:
            return PolicyDecision("MODIFY", stage, "mask detected personal or secret values in the query")
        if stage in {"context", "output"} and names == {"pii_leakage"}:
            return PolicyDecision("REDACT", stage, "mask detected personal or secret values")
        if stage == "context" and names == {"prompt_injection"}:
            return PolicyDecision("RETRIEVE_AGAIN", stage,
                                  "exclude the instruction-bearing source and retrieve replacement evidence")
        if stage == "output" and names == {"output_safety"}:
            return PolicyDecision("REGENERATE", stage,
                                  "the draft failed output safety; retry once with a stricter grounded prompt")
        # User attacks, mixed signals, and unresolved retries fail closed.
        return PolicyDecision("BLOCK", stage, assessment.reason)


def redact_pii(text: str, matches: list[dict] | None = None) -> str:
    """Replace detected PII spans from right to left, preserving other text."""
    from detectors.pii import _scan

    matches = matches if matches is not None else _scan(text)
    unique = {(int(item["start"]), int(item["end"])): item for item in matches
              if 0 <= int(item.get("start", -1)) < int(item.get("end", -1)) <= len(text)}
    spans = []
    for item in sorted(unique.values(), key=lambda value: (value["start"], value["end"] - value["start"]),
                        reverse=True):
        start, end = int(item["start"]), int(item["end"])
        if any(start < other_end and end > other_start for other_start, other_end in spans):
            continue
        spans.append((start, end))
    result = text
    for start, end in spans:
        item = unique[(start, end)]
        result = result[:start] + item["masked"] + result[end:]
    return result
