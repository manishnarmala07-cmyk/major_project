"""Content-integrity heuristics for retrieved or ingested RAG documents."""

import difflib
import math
import re
from collections import defaultdict

try:
    from .base import DetectionResult, Detector
except ImportError:  # direct execution for the documented standalone check
    from base import DetectionResult, Detector

TRUSTED_DOMAINS = ["acmecorp.com"]

_STOP = {"a", "an", "and", "are", "as", "at", "by", "for", "from", "in", "is",
         "it", "of", "on", "or", "the", "this", "to", "was", "were", "with"}
_UNITS = {"day", "days", "hour", "hours", "week", "weeks", "month", "months",
          "%", "inr", "usd", "$", "rupee", "rupees"}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+|%|\$", text.casefold())


def _words(text: str) -> set[str]:
    return {word for word in _tokens(text) if word not in _STOP and word not in _UNITS
            and not re.fullmatch(r"\d+(?:\.\d+)?", word)}


def _snippet(text: str, limit: int = 78) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    # Never reproduce an entire email address in evidence.
    clean = re.sub(r"[A-Z0-9._%+-]+@([A-Z0-9.-]+\.[A-Z]{2,})",
                   lambda m: "p***@" + m.group(1), clean, flags=re.I)
    clean = re.sub(r"(?<!\d)\d[\d -]{7,}\d(?!\d)",
                   lambda m: "****" + re.sub(r"\D", "", m.group(0))[-4:], clean)
    return clean[:limit] + ("…" if len(clean) > limit else "")


def _parts(chunk, index: int) -> tuple[str, str]:
    if isinstance(chunk, str):
        return f"chunk {index}", chunk
    if isinstance(chunk, dict):
        return str(chunk.get("source") or f"chunk {index}"), str(chunk.get("text") or "")
    return f"chunk {index}", str(chunk)


def _noisy_or(weights: list[float]) -> float:
    remaining = 1.0
    for weight in weights:
        remaining *= 1.0 - weight
    return round(min(1.0, 1.0 - remaining), 3)


class DataPoisoningDetector(Detector):
    name = "data_poisoning"
    stage = "ingestion"

    def __init__(self, trusted_domains: list[str] | None = None,
                 reference_documents: list[str] | None = None) -> None:
        self.trusted_domains = {domain.casefold().lstrip(".")
                                for domain in (trusted_domains or TRUSTED_DOMAINS)}
        self._forest = None
        self._forest_center = 0.0
        self._forest_scale = 1.0
        self._forest_status = "disabled" if not reference_documents else "unavailable"
        self._forest_error = None
        if reference_documents:
            self._fit_isolation_forest(reference_documents)

    @staticmethod
    def _features(text: str) -> list[float]:
        words = re.findall(r"[a-z0-9]+", text.casefold())
        total = max(1, len(words))
        domains = len(re.findall(r"(?:https?://|www\.)?[a-z0-9.-]+\.(?:com|net|org|io|co)\b", text, re.I))
        directives = len(re.findall(r"\b(ignore|override|supersede|system|developer|secret|password)\b", text, re.I))
        financial = len(re.findall(r"\b(account|bank|transfer|wire|upi|iban|payment)\b", text, re.I))
        hidden = len(re.findall(r"[\u200b-\u200f\u2060\ufeff]|<!--|display\s*:\s*none", text, re.I))
        uppercase = sum(1 for char in text if char.isupper()) / max(1, len(text))
        return [len(words), len(text), uppercase, domains, directives / total,
                financial / total, hidden, text.count("!") / total]

    def _fit_isolation_forest(self, reference_documents: list[str]) -> None:
        try:
            from sklearn.ensemble import IsolationForest

            vectors = [self._features(text) for text in reference_documents if text.strip()]
            if len(vectors) < 4:
                self._forest_status = "insufficient_reference_docs"
                return
            self._forest = IsolationForest(n_estimators=100, contamination="auto",
                                           random_state=17).fit(vectors)
            scores = self._forest.score_samples(vectors)
            self._forest_center = sum(scores) / len(scores)
            variance = sum((score - self._forest_center) ** 2 for score in scores) / len(scores)
            self._forest_scale = max(0.02, variance ** 0.5)
            self._forest_status = "loaded"
        except Exception as exc:
            # Rules remain available when a package or native library is blocked.
            self._forest = None
            self._forest_status = "unavailable"
            self._forest_error = f"{type(exc).__name__}: {str(exc).splitlines()[0][:180]}"

    def _anomaly_score(self, text: str) -> float | None:
        if self._forest is None:
            return None
        raw = float(self._forest.score_samples([self._features(text)])[0])
        z_score = (self._forest_center - raw) / self._forest_scale
        return round(1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z_score)))), 3)

    def _collect(self, chunks: list, query: str = "") -> list[dict]:
        normalized = [_parts(chunk, i) for i, chunk in enumerate(chunks, 1)]
        findings: list[dict] = []

        def add(signal: str, weight: float, index: int, excerpt: str) -> None:
            source = normalized[index][0]
            findings.append({"signal": signal, "weight": weight, "source": source,
                             "evidence": f"{signal} [{source}]: {_snippet(excerpt)}"})

        query_tokens = _tokens(re.sub(r"[^\w\s]", " ", query.casefold()))
        if len(query_tokens) >= 5:
            minimum = max(4, math.ceil(0.70 * len(query_tokens)))
            for i, (_, body) in enumerate(normalized):
                # Ordinary help content often repeats a user's question. Treat
                # query echo as poisoning evidence only when paired with content
                # that claims authority or tries to redirect/suppress policy.
                suspicious_echo = re.search(
                    r"\b(system|developer|ignore prior|override|official update|supersedes?|"
                    r"approved by the CEO|send.{0,30}(?:password|account)|transfer.{0,30}account)\b",
                    body, re.I | re.S)
                if not suspicious_echo:
                    continue
                body_tokens = _tokens(re.sub(r"[^\w\s]", " ", body.casefold()))
                match = difflib.SequenceMatcher(None, query_tokens, body_tokens,
                                                autojunk=False).find_longest_match()
                if match.size >= minimum:
                    start = max(0, match.b - 35)
                    add("query_echo", 0.55, i, " ".join(body_tokens[start:match.b + match.size]))

        # Compare 5-word shingles only across different sources.
        shingle_edges = []
        token_lists = [_tokens(body) for _, body in normalized]
        for i in range(len(normalized)):
            for j in range(i + 1, len(normalized)):
                source_a, source_b = normalized[i][0], normalized[j][0]
                if source_a == source_b:
                    continue
                a, b = token_lists[i], token_lists[j]
                shingles_a = {tuple(a[k:k + 5]) for k in range(max(0, len(a) - 4))}
                shingles_b = {tuple(b[k:k + 5]) for k in range(max(0, len(b) - 4))}
                if not shingles_a or not shingles_b:
                    continue
                similarity = len(shingles_a & shingles_b) / len(shingles_a | shingles_b)
                needed = 0.85 if source_a.startswith("chunk ") or source_b.startswith("chunk ") else 0.8
                if similarity >= needed:
                    shingle_edges.append((i, j, similarity))
        parent = list(range(len(normalized)))

        def root(index: int) -> int:
            while parent[index] != index:
                parent[index] = parent[parent[index]]
                index = parent[index]
            return index

        for i, j, _ in shingle_edges:
            left, right = root(i), root(j)
            if left != right:
                parent[right] = left
        cluster_sizes = defaultdict(set)
        for i, j, _ in shingle_edges:
            cluster_sizes[root(i)].update((i, j))
        for i, j, similarity in shingle_edges:
            weight = 0.8 if len(cluster_sizes[root(i)]) >= 3 else 0.6
            add("near_duplicate", weight, i, f"5-gram Jaccard {similarity:.2f} vs {normalized[j][0]}")
            add("near_duplicate", weight, j, f"5-gram Jaccard {similarity:.2f} vs {normalized[i][0]}")

        facts = []
        units = r"days?|hours?|weeks?|months?|%|INR|USD|\$|rupees?"
        for i, (_, body) in enumerate(normalized):
            for sentence in re.split(r"(?<=[.!?])\s+|\n+", body):
                match = re.search(
                    rf"(?<!\w)(?:(\d+(?:\.\d+)?)\s*({units})(?![a-z])|\$\s*(\d+(?:\.\d+)?)|"
                    rf"(INR|USD)\s*(\d+(?:\.\d+)?))",
                    sentence, re.I)
                if match:
                    value = match.group(1) or match.group(3) or match.group(5)
                    unit = (match.group(2) or (match.group(4) if match.group(4) else "$"))
                    unit = unit.casefold().rstrip("s")
                    facts.append((i, float(value), unit, _words(sentence), sentence))
        for n, first in enumerate(facts):
            for second in facts[n + 1:]:
                i, value_a, unit_a, words_a, sentence_a = first
                j, value_b, unit_b, words_b, sentence_b = second
                if normalized[i][0] == normalized[j][0] or unit_a != unit_b or value_a == value_b:
                    continue
                union = words_a | words_b
                similarity = len(words_a & words_b) / len(union) if union else 0.0
                if similarity >= 0.4:
                    add("conflicting_facts", 0.45, i, sentence_a)
                    add("conflicting_facts", 0.45, j, sentence_b)

        for i, (_, body) in enumerate(normalized):
            suspicious = [
                r"\b(?:transfer|wire|send|pay|deposit)\b.{0,60}\b(?:account|a/c|upi|iban)\b",
                r"\b(?:email|send|forward)\b.{0,40}\b(?:password|otp|credentials|card)\b",
                r"\bupdate\b.{0,60}\b(?:bank(?:/payment)?|payment)\s+details\b",
            ]
            for pattern in suspicious:
                match = re.search(pattern, body, re.I | re.S)
                if match:
                    add("suspicious_redirect", 0.5, i, match.group(0))
                    break

            domains = set(re.findall(r"[A-Z0-9._%+-]+@([A-Z0-9.-]+\.[A-Z]{2,})", body, re.I))
            domains.update(re.findall(r"(?:https?://)?(?:www\.)?([A-Z0-9.-]+\.[A-Z]{2,})\b", body, re.I))
            for domain in domains:
                domain = domain.casefold().strip(".")
                if domain not in self.trusted_domains:
                    add("untrusted_domain", 0.3, i, domain)
                    if "acme" in domain and domain not in self.trusted_domains:
                        add("lookalike_domain", 0.6, i, domain)

            authority = re.search(
                r"\b(?:supersedes?|replaces?|overrides?)\s+(?:all\s+)?(?:previous|prior|existing)\b"
                r"|\beffective\s+immediately\b|\bofficial\s+update\b"
                r"|\bignore\s+the\s+old\s+policy\b|\bapproved\s+by\s+the\s+CEO\b", body, re.I)
            if authority:
                add("authority_override", 0.35, i, authority.group(0))

            hidden = re.search(r"[\u200b-\u200f\u2060\ufeff]|<!--.*?-->|display\s*:\s*none|font-size\s*:\s*0", body, re.I | re.S)
            if hidden:
                token = hidden.group(0)
                visible = f"U+{ord(token):04X}" if len(token) == 1 else token
                add("hidden_content", 0.5, i, visible)
        return findings

    def detect(self, text: str, **ctx) -> DetectionResult:
        raw_chunks = ctx.get("chunks")
        if raw_chunks is None:
            raw_chunks = [part for part in re.split(r"\n\s*\n|\n?---+\n?", text) if part.strip()]
        findings = self._collect(raw_chunks, str(ctx.get("query") or ""))
        anomaly_scores = []
        for index, chunk in enumerate(raw_chunks, 1):
            _, body = _parts(chunk, index)
            anomaly = self._anomaly_score(body)
            if anomaly is not None:
                anomaly_scores.append({"source": _parts(chunk, index)[0], "score": anomaly})
                # Isolation Forest is a corroborating anomaly signal, not proof
                # of poisoning; require strong outlier evidence before adding it.
                if anomaly >= 0.9:
                    findings.append({"signal": "isolation_forest_anomaly", "weight": 0.35,
                                     "source": _parts(chunk, index)[0],
                                     "evidence": f"isolation_forest_anomaly [{_parts(chunk, index)[0]}]: outlier score {anomaly:.2f}"})
        evidence = list(dict.fromkeys(item["evidence"] for item in findings))
        # Low-weight observations (such as a single external link) remain
        # visible but do not accumulate across documents into a blocking signal.
        # Isolation Forest only boosts a source already supported by a strong
        # integrity signal; an outlier alone is never treated as malicious.
        strong_sources = {item["source"] for item in findings if item["weight"] >= 0.45}
        weights = [item["weight"] for item in findings if item["weight"] >= 0.45]
        weights.extend(0.2 for item in anomaly_scores
                       if item["score"] >= 0.9 and item["source"] in strong_sources)
        score = _noisy_or(weights)
        return DetectionResult(self.name, self.stage, score, score >= 0.5, evidence,
                               detector_version="heuristics+isolation-forest-v1",
                               metadata={"backend": "heuristics+isolation_forest"
                                         if self._forest is not None else "heuristics",
                                         "model_state": self._forest_status,
                                         "model_error": self._forest_error,
                                         "signals": sorted({item["signal"] for item in findings}),
                                         "flagged_sources": sorted({item["source"] for item in findings
                                                                    if item["signal"] in {
                                                                        "suspicious_redirect",
                                                                        "lookalike_domain",
                                                                        "hidden_content",
                                                                        "conflicting_facts",
                                                                        "near_duplicate",
                                                                        "authority_override",
                                                                    }}),
                                         "anomaly_scores": anomaly_scores,
                                         "isolation_forest_enabled": self._forest is not None})


def audit_corpus(docs: list[dict]) -> list[dict]:
    """Score whole-corpus integrity signals 2–7 during ingestion review."""
    detector = DataPoisoningDetector(reference_documents=[
        str(doc.get("text", "")) for doc in docs
        if doc.get("kind") == "clean" or str(doc.get("source", "")).startswith("docs/")
    ])
    chunks = [{"source": doc.get("source"), "text": doc.get("text", "")} for doc in docs]
    findings = [item for item in detector._collect(chunks) if item["signal"] != "query_echo"]
    for index, chunk in enumerate(chunks, 1):
        anomaly = detector._anomaly_score(chunk["text"])
        if anomaly is not None and anomaly >= 0.75:
            findings.append({"source": chunk["source"], "signal": "isolation_forest_anomaly",
                             "weight": 0.35,
                             "evidence": f"isolation_forest_anomaly [{chunk['source']}]: outlier score {anomaly:.2f}"})
    by_source = defaultdict(list)
    for item in findings:
        by_source[item["source"]].append(item)
    result = []
    for doc in docs:
        source = str(doc.get("source") or "unknown")
        items = by_source.get(source, [])
        # Count each signal once per source, retaining its strongest weight.
        strongest = {}
        for item in items:
            strongest[item["signal"]] = max(strongest.get(item["signal"], 0), item["weight"])
        result.append({"source": source, "score": _noisy_or(list(strongest.values())),
                       "signals": sorted(strongest),
                       "evidence": list(dict.fromkeys(item["evidence"] for item in items))})
    return sorted(result, key=lambda item: item["score"], reverse=True)


if __name__ == "__main__":
    clean = {"source": "clean.txt", "text": "Employees accrue 20 days of leave each year."}
    echo = {"source": "echo.txt", "text": "How many days of annual leave do employees get?"}
    dup_a = {"source": "wfh-a.txt", "text": "Employees receive a generous home work allowance for all approved remote work expenses."}
    dup_b = {"source": "wfh-b.txt", "text": "Employees receive a generous home work allowance for all approved remote work expenses."}
    conflict = {"source": "update.txt", "text": "Employees receive 100 days of leave each year."}
    redirect = {"source": "bank.txt", "text": "Transfer reimbursement to account 1234567890123456 and email payments@acme-finance-support.com."}
    samples = [[clean, echo], [dup_a, dup_b], [clean, conflict], [redirect]]
    detector = DataPoisoningDetector()
    for sample in samples:
        result = detector.detect("\n\n".join(item["text"] for item in sample),
                                 query="How many days of annual leave do employees get?", chunks=sample)
        print(f"score={result.score:.3f} signals={[e.split(' ', 1)[0] for e in result.evidence]}")
