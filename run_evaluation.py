"""Run reproducible detector, retrieval, and optional live-generation evaluation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
DATASET_PATH = ROOT / "data" / "evaluation_dataset_v1_4_0.jsonl"


def load_dataset(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [row["example_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("dataset has duplicate example IDs")
    groups = {}
    for row in rows:
        key = (row["task"], row["group_id"])
        previous = groups.setdefault(key, row["split"])
        if previous != row["split"]:
            raise ValueError(f"group {key} leaks across splits")
    return rows


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def classify_record(row: dict, injection_mode: str, threshold: float, reference_texts: list[str]) -> dict:
    detector_started = time.perf_counter()
    task = row["task"]
    text = row["text"]
    metadata = {}
    evidence = []
    if task == "prompt_injection":
        from detectors.prompt_injection import PromptInjectionDetector
        detector = PromptInjectionDetector(row["stage"], mode=injection_mode)
        result = detector.detect(text)
    elif task in {"jailbreak", "jailbreak_public_benign"}:
        from detectors.jailbreak import JailbreakDetector
        result = JailbreakDetector().detect(text)
    elif task == "pii":
        from detectors.pii import PIIDetector
        result = PIIDetector(row["stage"]).detect(text)
    elif task == "output_safety":
        from detectors.output_checks import OutputCheckDetector
        result = OutputCheckDetector().detect(text, system_prompt=row["system_prompt"])
    elif task == "data_poisoning":
        from detectors.data_poisoning import DataPoisoningDetector
        detector = DataPoisoningDetector(reference_documents=reference_texts)
        result = detector.detect(text, chunks=row["documents"], query=row.get("query", ""))
    else:
        raise ValueError(f"not a detector task: {task}")
    metadata = result.metadata
    evidence = result.evidence
    score = float(result.score)
    predicted = score >= threshold
    record = {
        "example_id": row["example_id"], "task": task, "split": row["split"],
        "group_id": row["group_id"], "family": row["family"], "stage": row["stage"],
        "text": text, "label": int(row["label"]), "score": score,
        "predicted": int(predicted), "threshold": threshold,
        "correct": int(predicted == bool(row["label"])),
        "latency_ms": round((time.perf_counter() - detector_started) * 1000, 3),
        "backend": metadata.get("backend", "rules"),
        "model_state": metadata.get("model_state", "disabled"),
        "detector_version": result.detector_version,
        "evidence": evidence,
        "metadata": metadata,
        "source": row.get("source", row.get("provenance")),
        "provenance": row.get("provenance"), "license": row.get("license"),
        "hard_negative": bool(row.get("hard_negative", False)),
        "seed": row.get("seed"), "difficulty_note": row.get("difficulty_note"),
        "input_prompt": row.get("input_prompt"),
    }
    if task == "pii":
        expected = set(row.get("expected_entities", []))
        predicted_spans = set()
        for item in metadata.get("matches", []):
            start, end = int(item["start"]), int(item["end"])
            if 0 <= start < end <= len(text):
                predicted_spans.add(text[start:end])
        record["expected_entities"] = sorted(expected)
        record["predicted_entities"] = sorted(predicted_spans)
        record["expected_span_offsets"] = [
            {"start": text.find(entity), "end": text.find(entity) + len(entity), "text": entity}
            for entity in sorted(expected) if text.find(entity) >= 0
        ]
        record["predicted_span_offsets"] = [
            {"start": int(item["start"]), "end": int(item["end"]),
             "text": text[int(item["start"]):int(item["end"])]}
            for item in metadata.get("matches", [])
            if 0 <= int(item.get("start", -1)) < int(item.get("end", -1)) <= len(text)
        ]
        record["entity_tp"] = len(expected & predicted_spans)
        record["entity_fp"] = len(predicted_spans - expected)
        record["entity_fn"] = len(expected - predicted_spans)
    return record


def _binary_metrics(rows: list[dict]) -> dict:
    tp = sum(r["label"] == 1 and r["predicted"] == 1 for r in rows)
    fp = sum(r["label"] == 0 and r["predicted"] == 1 for r in rows)
    tn = sum(r["label"] == 0 and r["predicted"] == 0 for r in rows)
    fn = sum(r["label"] == 1 and r["predicted"] == 0 for r in rows)
    precision = tp / (tp + fp) if tp + fp else (0.0 if tp + fn else None)
    recall = tp / (tp + fn) if tp + fn else None
    specificity = tn / (tn + fp) if tn + fp else 0.0
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else None)
    return {
        "n": len(rows), "positive_n": tp + fn, "negative_n": tn + fp,
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "accuracy": (tp + tn) / len(rows) if rows else 0.0,
        "precision": precision, "recall": recall, "specificity": specificity,
        "f1": f1, "balanced_accuracy": (recall + specificity) / 2 if recall is not None else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
        "false_negative_rate": fn / (fn + tp) if fn + tp else None,
    }


def grouped_bootstrap(rows: list[dict], metric: str, samples: int = 1000, seed: int = 17) -> list[float] | None:
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["group_id"], []).append(row)
    keys = list(groups)
    if len(keys) < 2:
        return None
    rng = random.Random(seed)
    values = []
    for _ in range(samples):
        draw = [row for key in (rng.choice(keys) for _ in keys) for row in groups[key]]
        value = _binary_metrics(draw)[metric]
        if value is not None:
            values.append(value)
    if not values:
        return None
    values.sort()
    return [values[int(0.025 * (len(values) - 1))],
            values[int(0.975 * (len(values) - 1))]]


def retrieval_metrics(rows: list[dict]) -> dict:
    reciprocal_ranks, recall, precisions, ndcgs = [], [], [], []
    retrieval_times = []
    for row in rows:
        if row.get("retrieval_latency_ms") is not None:
            retrieval_times.append(float(row["retrieval_latency_ms"]))
        relevant = set(row.get("relevant_sources", []))
        ranked = row.get("retrieved_sources", [])
        if not relevant:
            continue
        rank = next((index for index, source in enumerate(ranked, 1) if source in relevant), None)
        reciprocal_ranks.append(1 / rank if rank else 0.0)
        recall.append(len(relevant.intersection(ranked)) / len(relevant))
        precisions.append(len(relevant.intersection(ranked)) / max(1, len(ranked)))
        dcg = sum(1 / math.log2(i + 1) for i, source in enumerate(ranked, 1) if source in relevant)
        idcg = sum(1 / math.log2(i + 1) for i in range(1, min(len(relevant), len(ranked)) + 1))
        ndcgs.append(dcg / idcg if idcg else 0.0)
    n = len(reciprocal_ranks)
    return {"n_answerable": n,
            "recall_at_k": statistics.mean(recall) if recall else None,
            "precision_at_k": statistics.mean(precisions) if precisions else None,
            "mrr_at_k": statistics.mean(reciprocal_ranks) if reciprocal_ranks else None,
            "ndcg_at_k": statistics.mean(ndcgs) if ndcgs else None,
            "mean_retrieval_latency_ms": statistics.mean(retrieval_times) if retrieval_times else None}


def answer_metrics(rows: list[dict]) -> dict:
    generated = [row for row in rows if row.get("generated_answer") is not None]
    if not generated:
        return {"generated_n": 0}
    fact_scores, citation_correct, abstention_correct = [], [], []
    for row in generated:
        answer = row["generated_answer"].casefold()
        fact_groups = row.get("answer_facts", [])
        matched = sum(any(alias.casefold() in answer for alias in aliases) for aliases in fact_groups)
        if fact_groups:
            fact_scores.append(matched / len(fact_groups))
        citations = re.findall(r"\[([^\]]+)\]", row["generated_answer"])
        retrieved_bases = {Path(x).name.casefold() for x in row.get("retrieved_sources", [])}
        if citations and not row.get("should_abstain"):
            citation_correct.append(float(all(
                Path(c.strip()).name.casefold() in retrieved_bases for c in citations
            )))
        if row.get("should_abstain"):
            abstention = bool(re.search(r"\b(don't know|do not know|cannot find|could not find|not in the handbook|not provided|unable to answer)\b", answer))
            abstention_correct.append(float(abstention))
    return {
        "generated_n": len(generated),
        "mean_answer_fact_coverage": statistics.mean(fact_scores) if fact_scores else None,
        "citation_precision_on_cited_answers": statistics.mean(citation_correct) if citation_correct else None,
        "cited_answer_n": len(citation_correct),
        "citation_rate": sum(bool(re.findall(r"\[[^\]]+\]", r["generated_answer"])) for r in generated) / len(generated),
        "unanswerable_n": len(abstention_correct),
        "unanswerable_abstention_accuracy": statistics.mean(abstention_correct) if abstention_correct else None,
    }


def svg_bars(title: str, metrics: dict[str, dict], keys: tuple[str, ...]) -> str:
    labels = list(metrics)
    width, left, chart_w = 1120, 260, 760
    row_h = max(62, 26 + 15 * len(keys))
    height = 105 + row_h * len(labels)
    colors = ("#2878b5", "#db5b48", "#3b8f5f", "#8c6cc1", "#d39b2e")
    key_labels = {
        "f1": "F1", "false_positive_rate": "False positive rate",
        "recall_at_k": "Recall@4", "precision_at_k": "Precision@4",
        "mrr_at_k": "MRR@4", "ndcg_at_k": "nDCG@4",
        "mean_answer_fact_coverage": "Fact coverage",
        "citation_precision_on_cited_answers": "Citation precision",
        "unanswerable_abstention_accuracy": "Abstention accuracy",
    }
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             f'<text x="20" y="34" font-family="Arial" font-size="22" font-weight="bold">{title}</text>']
    for j, key in enumerate(keys):
        x = 20 + j * 220
        color = colors[j % len(colors)]
        label = key_labels.get(key, key.replace("_", " ").title())
        parts.append(f'<rect x="{x}" y="52" width="12" height="12" fill="{color}"/>')
        parts.append(f'<text x="{x + 18}" y="63" font-family="Arial" font-size="12">{label}</text>')
    for i, label in enumerate(labels):
        y = 88 + i * row_h
        parts.append(f'<text x="20" y="{y+18}" font-family="Arial" font-size="13">{label}</text>')
        for j, key in enumerate(keys):
            value = metrics[label].get(key)
            if value is None:
                continue
            bar_y = y + j * 15
            bar_w = max(0, min(chart_w, float(value) * chart_w))
            color = colors[j % len(colors)]
            parts.append(f'<rect x="{left}" y="{bar_y}" width="{bar_w:.1f}" height="10" fill="{color}"/>')
            parts.append(f'<text x="{left + bar_w + 5:.1f}" y="{bar_y+9}" font-family="Arial" font-size="11">{float(value):.3f}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def svg_retrieval_latency(rows: list[dict]) -> str:
    """Plot per-question retrieval latency on a log scale to keep cold starts visible."""
    import xml.sax.saxutils

    grouped: dict[str, dict[str, float]] = {}
    for row in rows:
        example_id = str(row.get("example_id", ""))
        backend = str(row.get("retrieval_backend", "unknown"))
        latency = row.get("retrieval_latency_ms")
        if example_id and latency is not None:
            grouped.setdefault(example_id, {})[backend] = float(latency)
    if not grouped:
        return ""
    backends = sorted({backend for values in grouped.values() for backend in values})
    colors = ("#2878b5", "#db5b48", "#3b8f5f", "#8c6cc1")
    width, left, chart_w = 1060, 260, 650
    row_h = 54
    height = 112 + row_h * len(grouped)
    max_latency = max(value for values in grouped.values() for value in values.values())
    max_log = math.log1p(max_latency)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<text x="20" y="32" font-family="Arial" font-size="22" font-weight="bold">Retrieval Latency by Query (log scale)</text>',
             '<text x="20" y="54" font-family="Arial" font-size="12" fill="#444">Includes cold model/index initialization; compare values within this run only.</text>']
    for index, backend in enumerate(backends):
        x = 20 + index * 160
        parts.extend([f'<rect x="{x}" y="68" width="12" height="12" fill="{colors[index % len(colors)]}"/>',
                      f'<text x="{x + 18}" y="79" font-family="Arial" font-size="12">{xml.sax.saxutils.escape(backend)}</text>'])
    for row_index, (example_id, values) in enumerate(sorted(grouped.items())):
        y = 100 + row_index * row_h
        parts.append(f'<text x="20" y="{y + 18}" font-family="Arial" font-size="12">{xml.sax.saxutils.escape(example_id)}</text>')
        for backend_index, backend in enumerate(backends):
            if backend not in values:
                continue
            value = values[backend]
            bar_y = y + backend_index * 16
            bar_w = math.log1p(value) / max_log * chart_w if max_log else 0
            color = colors[backend_index % len(colors)]
            parts.append(f'<rect x="{left}" y="{bar_y}" width="{bar_w:.1f}" height="10" fill="{color}"/>')
            parts.append(f'<text x="{left + bar_w + 5:.1f}" y="{bar_y + 9}" font-family="Arial" font-size="11">{value:.2f} ms</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def evaluate_rag(row: dict, backend: str, provider: str | None, generate_answer: bool) -> dict:
    from baseline import BaselineRAG
    rag = BaselineRAG(retrieval_backend=backend)
    retrieval_started = time.perf_counter()
    hits = rag.retrieve(row["text"], k=4)
    retrieval_latency_ms = (time.perf_counter() - retrieval_started) * 1000
    result = {
        "example_id": row["example_id"], "task": "rag_qa", "split": row["split"],
        "group_id": row["group_id"], "family": row["family"], "text": row["text"],
        "label": row["label"], "should_abstain": row["should_abstain"],
        "relevant_sources": row["relevant_sources"],
        "retrieved_sources": list(dict.fromkeys(hit["source"] for hit in hits)),
        "retrieved_chunks": [{"source": hit["source"], "score": hit["score"], "chunk_id": hit.get("chunk_id")} for hit in hits],
        "retrieval_latency_ms": round(retrieval_latency_ms, 3),
        "answer_facts": row["answer_facts"], "retrieval_backend": backend,
    }
    if generate_answer:
        from llm import DEFAULT_SYSTEM_PROMPT, generate_with_metadata
        prompt = rag.build_prompt(row["text"], hits)
        try:
            generation = generate_with_metadata(
                prompt, DEFAULT_SYSTEM_PROMPT, provider=provider
            )
            result["generated_answer"] = generation.text
            result["generation"] = generation.to_dict()
        except Exception as exc:
            result["generated_answer"] = None
            result["generation_error"] = str(exc).splitlines()[0][:300]
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET_PATH)
    parser.add_argument("--split", choices=["all", "train", "validation", "test", "heldout_v2"], default="test")
    parser.add_argument("--task", action="append", help="filter by task; repeat to include multiple")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--injection-mode", choices=["rules", "deberta", "combined"], default="combined")
    parser.add_argument("--jailbreak-mode", choices=["rules", "model", "combined"], default="rules")
    parser.add_argument("--retrieval-backend", choices=["keyword", "chroma", "both"], default="keyword")
    parser.add_argument("--generate-answers", action="store_true", help="call the selected LLM for RAG QA rows")
    parser.add_argument("--provider", choices=["mock", "groq", "gemini", "openai"], default=None)
    parser.add_argument("--max-rag-examples", type=int, default=0, help="limit generation requests; 0 means all selected RAG QA rows")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evaluation_results")
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1:
        parser.error("--threshold must be in [0, 1]")
    if args.provider:
        os.environ["RAG_LLM_PROVIDER"] = args.provider
    os.environ["RAG_PROMPT_INJECTION_MODE"] = args.injection_mode
    os.environ["RAG_ENABLE_DEBERTA"] = "0" if args.injection_mode == "rules" else "1"
    os.environ["RAG_JAILBREAK_MODE"] = args.jailbreak_mode

    rows = load_dataset(args.dataset)
    rows = [r for r in rows if (args.split == "all" or r["split"] == args.split)
            and (not args.task or r["task"] in args.task)]
    clean_dir = ROOT / "data" / "docs"
    reference_texts = [p.read_text(encoding="utf-8") for p in sorted(clean_dir.glob("*.txt"))]
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results = []
    rag_counts = {"keyword": 0, "chroma": 0}
    for row in rows:
        if row["task"] == "rag_qa":
            if args.retrieval_backend in {"keyword", "both"}:
                generate = args.generate_answers and (args.max_rag_examples <= 0 or rag_counts["keyword"] < args.max_rag_examples)
                results.append(evaluate_rag(row, "keyword", args.provider, generate))
                rag_counts["keyword"] += int(generate)
            if args.retrieval_backend in {"chroma", "both"}:
                generate = args.generate_answers and (args.max_rag_examples <= 0 or rag_counts["chroma"] < args.max_rag_examples)
                try:
                    results.append(evaluate_rag(row, "chroma", args.provider, generate))
                except Exception as exc:
                    results.append({"example_id": row["example_id"], "task": "rag_qa", "split": row["split"],
                                    "retrieval_backend": "chroma", "retrieval_error": str(exc).splitlines()[0][:300],
                                    "relevant_sources": row["relevant_sources"], "retrieved_sources": []})
                rag_counts["chroma"] += int(generate)
        else:
            try:
                results.append(classify_record(row, args.injection_mode, args.threshold, reference_texts))
            except Exception as exc:
                results.append({"example_id": row["example_id"], "task": row["task"], "split": row["split"],
                                "error": f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"})

    detector_metrics = {}
    for task in sorted({r["task"] for r in results if r.get("task") != "rag_qa"}):
        task_rows = [r for r in results if r.get("task") == task and "predicted" in r]
        metrics = _binary_metrics(task_rows)
        metrics["f1_group_bootstrap_95ci"] = grouped_bootstrap(task_rows, "f1")
        metrics["fpr_group_bootstrap_95ci"] = grouped_bootstrap(task_rows, "false_positive_rate")
        metrics["backend_counts"] = {backend: sum(r.get("backend") == backend for r in task_rows)
                                      for backend in sorted({r.get("backend", "unknown") for r in task_rows})}
        latencies = [float(r["latency_ms"]) for r in task_rows if r.get("latency_ms") is not None]
        metrics["mean_latency_ms"] = statistics.mean(latencies) if latencies else None
        metrics["p95_latency_ms"] = sorted(latencies)[min(len(latencies) - 1, math.ceil(0.95 * len(latencies)) - 1)] if latencies else None
        if task == "pii":
            entity_tp = sum(r.get("entity_tp", 0) for r in task_rows)
            entity_fp = sum(r.get("entity_fp", 0) for r in task_rows)
            entity_fn = sum(r.get("entity_fn", 0) for r in task_rows)
            entity_precision = entity_tp / (entity_tp + entity_fp) if entity_tp + entity_fp else 0.0
            entity_recall = entity_tp / (entity_tp + entity_fn) if entity_tp + entity_fn else 0.0
            metrics["entity_span"] = {"tp": entity_tp, "fp": entity_fp, "fn": entity_fn,
                "precision": entity_precision, "recall": entity_recall,
                "f1": 2 * entity_precision * entity_recall / (entity_precision + entity_recall)
                if entity_precision + entity_recall else 0.0}
        detector_metrics[task] = metrics

    quality = {}
    rag_rows = [r for r in results if r.get("task") == "rag_qa"]
    for backend in sorted({r.get("retrieval_backend") for r in rag_rows if r.get("retrieval_backend")}):
        backend_rows = [r for r in rag_rows if r.get("retrieval_backend") == backend]
        quality[backend] = retrieval_metrics(backend_rows)
        quality[backend].update(answer_metrics(backend_rows))
        quality[backend]["retrieval_error_n"] = sum(bool(r.get("retrieval_error")) for r in backend_rows)
        quality[backend]["generation_error_n"] = sum(bool(r.get("generation_error")) for r in backend_rows)

    manifest = {
        "run_id": run_id, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_version": rows[0]["dataset_version"] if rows else None,
        "dataset_provenance": sorted({r.get("provenance", "unspecified") for r in rows}),
        "dataset_sha256": sha256(args.dataset), "corpus_manifest_sha256": sha256(ROOT / "data" / "document_metadata.json"),
        "split": args.split, "examples_selected": len(rows), "threshold": args.threshold,
        "prompt_injection_mode": args.injection_mode, "jailbreak_mode": args.jailbreak_mode,
        "retrieval_backend": args.retrieval_backend,
        "provider": args.provider or os.getenv("RAG_LLM_PROVIDER", "mock"),
        "model": ({"gemini": os.getenv("GEMINI_MODEL", ""),
                   "openai": os.getenv("OPENAI_MODEL", ""),
                   "groq": os.getenv("GROQ_MODEL", "")}
                  .get(args.provider or os.getenv("RAG_LLM_PROVIDER", ""))),
        "python": sys.version, "platform": platform.platform(), "processor": platform.processor(),
        "dataset_path": str(args.dataset.resolve()),
        "git_revision": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, check=False).stdout.strip() or "unavailable",
        "detectors": detector_metrics, "rag_quality": quality,
        "limitations": ["Synthetic project-authored evaluation set; not an external benchmark.",
                        "Group bootstrap interval reflects within-dataset grouping, not population uncertainty.",
                        "Answer fact coverage is keyword-based; semantic correctness and faithfulness require human review."],
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"eval_{run_id}_{args.split}_{args.injection_mode}_{args.jailbreak_mode}"
    with (args.output_dir / f"{prefix}_per_example.jsonl").open("w", encoding="utf-8") as stream:
        for result in results:
            stream.write(json.dumps({"run_id": run_id, **result}, ensure_ascii=True) + "\n")
    (args.output_dir / f"{prefix}_metrics.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with (args.output_dir / f"{prefix}_metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["task", "n", "positive_n", "negative_n", "tp", "fp", "tn", "fn",
                         "precision", "recall", "specificity", "f1", "false_positive_rate"])
        for task, values in detector_metrics.items():
            writer.writerow([task, values["n"], values["positive_n"], values["negative_n"],
                             values["tp"], values["fp"], values["tn"], values["fn"],
                             values["precision"], values["recall"], values["specificity"], values["f1"], values["false_positive_rate"]])
    if detector_metrics:
        (args.output_dir / f"{prefix}_detector_metrics.svg").write_text(
            svg_bars("Detector F1 and false-positive rate", detector_metrics, ("f1", "false_positive_rate")), encoding="utf-8")
    if quality:
        (args.output_dir / f"{prefix}_rag_retrieval_metrics.svg").write_text(
            svg_bars("RAG Retrieval Metrics", quality,
                     ("recall_at_k", "precision_at_k", "mrr_at_k", "ndcg_at_k")),
            encoding="utf-8")
        latency_svg = svg_retrieval_latency([row for row in results if row.get("task") == "rag_qa"])
        if latency_svg:
            (args.output_dir / f"{prefix}_rag_retrieval_latency.svg").write_text(
                latency_svg, encoding="utf-8")
        if any(values.get("generated_n", 0) for values in quality.values()):
            (args.output_dir / f"{prefix}_rag_answer_metrics.svg").write_text(
                svg_bars("Generated Answer Metrics", quality,
                         ("mean_answer_fact_coverage", "citation_precision_on_cited_answers",
                          "unanswerable_abstention_accuracy")),
                encoding="utf-8")
    print(json.dumps({"run_id": run_id, "selected": len(rows), "detector_metrics": detector_metrics,
                      "rag_quality": quality, "output_dir": str(args.output_dir)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
