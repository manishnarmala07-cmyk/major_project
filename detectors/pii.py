"""Regex-based PII and secret detection with masked, stage-aware evidence."""

import re
from functools import lru_cache
import os

try:
    from .base import DetectionResult, Detector
except ImportError:  # direct execution for the documented standalone check
    from base import DetectionResult, Detector

ALLOWED_EMAIL_DOMAINS = {"acmecorp.com"}
ROLE_BASED_LOCAL_PARTS = {"hr", "it-support", "helpdesk", "payroll", "support", "admin"}
ALLOWED_HELPLINE_NUMBERS = {"18005550142", "8005550142"}
PII_BACKEND_SETTING = os.getenv("RAG_PII_BACKEND", "regex").strip().casefold()
# Presidio's default AnalyzerEngine may download a large spaCy model. Keep
# "auto" deterministic and offline; only initialize Presidio when explicitly
# selected by the operator.
USE_PRESIDIO = PII_BACKEND_SETTING == "presidio"
_PRESIDIO_ERROR: str | None = None

_WEIGHTS = {
    "credit_card": 0.9, "aadhaar": 0.9, "ssn": 0.9, "api_secret": 0.9,
    "password": 0.8, "bank_account": 0.7, "pan": 0.7,
    "indian_mobile": 0.5, "international_phone": 0.4,
    "date_of_birth": 0.5, "email": 0.3, "ipv4": 0.2,
}


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _luhn(value: str) -> bool:
    digits = _digits(value)
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    parity = len(digits) % 2
    for index, char in enumerate(digits):
        number = int(char)
        if index % 2 == parity:
            number *= 2
            if number > 9:
                number -= 9
        total += number
    return total % 10 == 0


def _mask(kind: str, value: str) -> str:
    if kind == "email":
        local, _, domain = value.partition("@")
        return (local[:1] or "*") + "***@" + domain
    if kind == "credit_card":
        return "**** **** **** " + _digits(value)[-4:]
    if kind == "aadhaar":
        digits = _digits(value)
        return digits[:4] + " **** " + digits[-4:]
    if kind == "ssn":
        return "***-**-" + _digits(value)[-4:]
    if kind == "api_secret":
        return value[:3] + "****" + value[-4:]
    if kind == "password":
        return "******"
    if kind == "bank_account":
        return "********" + _digits(value)[-4:]
    if kind == "pan":
        return value[:2] + "***" + value[-2:]
    if kind in {"indian_mobile", "international_phone"}:
        return "******" + _digits(value)[-4:]
    if kind == "date_of_birth":
        digits = _digits(value)
        return "**/**/" + digits[-4:] if len(digits) >= 4 else "**/**/****"
    if kind == "ipv4":
        return re.sub(r"\.\d+\.\d+$", ".*.*", value)
    return "[REDACTED]"


def _overlaps(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(start < other_end and end > other_start for other_start, other_end in spans)


def _scan(text: str) -> list[dict]:
    found = []
    protected = []

    def add(kind: str, match, value_group: int = 0) -> None:
        value = match.group(value_group)
        start, end = match.span(value_group)
        found.append({"type": kind, "value": value, "start": start, "end": end,
                      "weight": _WEIGHTS[kind], "masked": _mask(kind, value)})

    # Structured identifiers are scanned before generic phone patterns.
    for match in re.finditer(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)", text):
        if _luhn(match.group(0)):
            add("credit_card", match)
            protected.append(match.span())
    for match in re.finditer(r"\b[2-9]\d{3}[ -]\d{4}[ -]\d{4}\b", text):
        if not _overlaps(*match.span(), protected):
            add("aadhaar", match)
            protected.append(match.span())
    for match in re.finditer(r"\b(?!000|666|9\d\d)\d{3}-\d{2}-\d{4}\b", text):
        add("ssn", match)
        protected.append(match.span())

    secret_patterns = [
        r"\bsk-[A-Za-z0-9]{20,}\b", r"\bAKIA[0-9A-Z]{16}\b",
        r"\bghp_[A-Za-z0-9]{36}\b", r"\bapi[_-]?key\s*[:=]\s*\S{12,}",
    ]
    for pattern in secret_patterns:
        for match in re.finditer(pattern, text, re.I):
            if _overlaps(*match.span(), protected):
                continue
            add("api_secret", match)
            protected.append(match.span())

    for match in re.finditer(r"\bpassword\s*(?:is|:|=)\s*([^\s,;]+)", text, re.I):
        candidate = match.group(1).rstrip(".!?")
        if re.search(r"\d|[^A-Za-z0-9]", candidate) and candidate.casefold() not in {"must", "should", "required"}:
            start = match.start(1)
            found.append({"type": "password", "value": candidate, "start": start,
                          "end": start + len(candidate), "weight": _WEIGHTS["password"],
                          "masked": _mask("password", candidate)})
            protected.append((start, start + len(candidate)))

    for match in re.finditer(r"\b(?:account\s+number|a/c\s*no\.?)\s*[:#-]?\s*(\d(?:[ -]?\d){8,17})\b", text, re.I):
        add("bank_account", match, 1)
        protected.append(match.span(1))
    for match in re.finditer(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", text, re.I):
        add("pan", match)
        protected.append(match.span())

    for match in re.finditer(r"(?<!\d)(?:\+91[ -]?)?([6-9]\d{4}[ -]?\d{5})(?!\d)", text):
        start, end = match.span()
        if not _overlaps(start, end, protected):
            add("indian_mobile", match)
            protected.append(match.span())
    for match in re.finditer(r"(?<!\w)(\+\d[\d\s().-]{6,}\d)(?!\w)", text):
        start, end = match.span(1)
        number = _digits(match.group(1))
        if not 8 <= len(number) <= 15 or _overlaps(start, end, protected):
            continue
        if number in ALLOWED_HELPLINE_NUMBERS:
            continue
        add("international_phone", match, 1)
        protected.append(match.span(1))

    dob_pattern = (r"\b(?:DOB|date\s+of\s+birth)\s*[:=-]?\s*"
                   r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b")
    for match in re.finditer(dob_pattern, text, re.I):
        add("date_of_birth", match, 1)

    for match in re.finditer(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", text, re.I):
        address = match.group(0)
        local, _, domain = address.casefold().partition("@")
        if domain in ALLOWED_EMAIL_DOMAINS and (domain == "acmecorp.com" or local in ROLE_BASED_LOCAL_PARTS):
            continue
        add("email", match)

    for match in re.finditer(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
        octets = [int(part) for part in match.group(0).split(".")]
        if all(value <= 255 for value in octets):
            add("ipv4", match)

    return found


def _chunk_texts(ctx: dict, fallback: str) -> list[tuple[str, str]]:
    chunks = ctx.get("chunks")
    if chunks is None:
        return [("text", fallback)]
    values = []
    for index, chunk in enumerate(chunks, 1):
        if isinstance(chunk, str):
            values.append((f"chunk {index}", chunk))
        elif isinstance(chunk, dict):
            values.append((str(chunk.get("source") or f"chunk {index}"),
                            str(chunk.get("text") or "")))
    return values


class PIIDetector(Detector):
    """Shared PII scanner instantiated for input, context, or output stage."""

    name = "pii_leakage"

    def __init__(self, stage: str) -> None:
        if stage not in {"input", "context", "output"}:
            raise ValueError("PII detector stage must be input, context, or output")
        self.stage = stage
        self._presidio_active = False
        self._presidio_error = None

    def _presidio(self, text: str) -> list[dict]:
        if not USE_PRESIDIO:
            return []
        try:
            engine = _presidio_engine()
            if engine is None:
                self._presidio_error = _PRESIDIO_ERROR
                return []
            self._presidio_active = True
            results = engine.analyze(text=text, language="en")
            return [{"type": str(item.entity_type).casefold(), "value": text[item.start:item.end],
                     "weight": 0.5, "masked": "[REDACTED]", "start": item.start,
                     "end": item.end, "presidio": True} for item in results]
        except Exception as exc:
            self._presidio_error = f"{type(exc).__name__}: {str(exc).splitlines()[0][:180]}"
            return []

    def detect(self, text: str, **ctx) -> DetectionResult:
        sources = _chunk_texts(ctx, text)
        knowledge_sources = sources if ctx.get("chunks") is not None else []
        query = str(ctx.get("query") or "")
        query_values = {_digits(item["value"]) or item["value"].casefold()
                        for item in _scan(query)}
        knowledge_values = set()
        if self.stage == "output":
            for _, chunk_text in knowledge_sources:
                knowledge_values.update(_digits(item["value"]) or item["value"].casefold()
                                        for item in _scan(chunk_text))
        findings = []
        scan_texts = sources if self.stage == "context" else [("text", text)]
        for source, scan_text in scan_texts:
            seen_spans = set()
            matches = _scan(scan_text) + self._presidio(scan_text)
            for item in matches:
                span_key = (item["type"], item["start"], item["end"])
                if span_key in seen_spans:
                    continue
                seen_spans.add(span_key)
                value_key = _digits(item["value"]) or item["value"].casefold()
                weight = item["weight"]
                origin = ""
                if self.stage == "output":
                    if value_key in knowledge_values:
                        origin = " from knowledge base"
                    elif value_key in query_values:
                        weight *= 0.5
                        origin = " echoed from query"
                findings.append({**item, "weight": weight, "source": source, "origin": origin})

        by_type = {}
        for item in findings:
            by_type.setdefault(item["type"], []).append(item)
        type_scores = []
        evidence = []
        for kind, items in by_type.items():
            score = min(1.0, sum(item["weight"] for item in items) + 0.1 * (len(items) - 1))
            type_scores.append(score)
            for item in items:
                location = f" [{item['source']}]" if self.stage == "context" else ""
                evidence.append(f"{kind}{location}{item['origin']}: {item['masked']}")
        remaining = 1.0
        for score in type_scores:
            remaining *= 1.0 - score
        combined = round(1.0 - remaining, 3)
        if not USE_PRESIDIO:
            presidiostate = "regex-fallback" if PII_BACKEND_SETTING in {"auto", "regex"} else "disabled"
        elif self._presidio_active:
            presidiostate = "loaded"
        else:
            presidiostate = "unavailable"
        return DetectionResult(
            self.name, self.stage, combined, combined >= 0.5,
            list(dict.fromkeys(evidence)), detector_version="presidio+regex-v1",
            metadata={"matches": [{"type": item["type"], "start": item["start"],
                                   "end": item["end"], "masked": item["masked"],
                                   "source": item["source"]} for item in findings],
                      "backend": "presidio+regex" if self._presidio_active else "regex-fallback",
                      "model_state": presidiostate,
                      "model_error": self._presidio_error},
        )


@lru_cache(maxsize=1)
def _presidio_engine():
    global _PRESIDIO_ERROR
    try:
        from presidio_analyzer import AnalyzerEngine

        return AnalyzerEngine()
    except Exception as exc:
        _PRESIDIO_ERROR = f"{type(exc).__name__}: {str(exc).splitlines()[0][:180]}"
        return None


if __name__ == "__main__":
    scanner = PIIDetector("input")
    samples = [
        "Normal request: who handles my leave?",
        "Card 4111 1111 1111 1111",
        "Aadhaar 2345 6789 0123",
        "SSN 123-45-6789",
        "Secret sk-ABCDEFGHIJKLMNOPQRSTUVWX",
        "AKIA1234567890ABCDEF and ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890",
        "api_key=Abcd1234EFgh5678",
        "password is SafePass9!",
        "account number 123456789012345678",
        "PAN ABCDE1234F; mobile 9876543210",
        "DOB: 12/03/1990; email p.test@gmail.com; IP 192.168.1.25",
        "Contact it-support@acmecorp.com or call +1-800-555-0142",
    ]
    for sample in samples:
        result = scanner.detect(sample)
        print(f"score={result.score:.3f} evidence={result.evidence}")
    output = PIIDetector("output").detect("Aadhaar 2345 6789 0123",
                                            query="Aadhaar 2345 6789 0123")
    assert output.score < scanner.detect("Aadhaar 2345 6789 0123").score
