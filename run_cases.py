"""Headless comparison of every preset against its expected security outcome."""

import argparse
import csv
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import statistics
import time

os.environ["MOCK_LLM"] = "1"
# An API key in the local .env takes precedence over MOCK_LLM for interactive
# provider selection. The headless preset runner must stay deterministic and
# offline, so explicitly select the mock adapter here.
os.environ["RAG_LLM_PROVIDER"] = "mock"
os.environ["RAG_RETRIEVAL_BACKEND"] = "keyword"
os.environ["RAG_PII_BACKEND"] = "regex"

from baseline import BaselineRAG
from cases import CASES
from detectors.data_poisoning import DataPoisoningDetector
from detectors.jailbreak import JailbreakDetector
from detectors.output_checks import OutputCheckDetector
from detectors.pii import PIIDetector
from detectors.prompt_injection import PromptInjectionDetector
from middleware import SYSTEM_PROMPT, SecureRAG


def detector_set():
    # PII context scanning is intentionally omitted so PII case 10 can show the
    # output-stage control. The UI exposes that detector as an opt-in checkbox.
    return [PromptInjectionDetector("input"), PromptInjectionDetector("context"),
            JailbreakDetector(), OutputCheckDetector(),
            PIIDetector("input"), PIIDetector("output")]


def _percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) * quantile + 0.999999) - 1)))
    return round(ordered[index], 3)


def _latency_svg(records: list[dict], run_id: str) -> str:
    width, left, chart_width, row_height = 1120, 330, 680, 48
    height = 112 + row_height * len(records)
    maximum = max((max(row["baseline_latency_ms"], row["secured_latency_ms"])
                   for row in records), default=1.0) or 1.0
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<text x="20" y="32" font-family="Arial" font-size="22" font-weight="bold">Preset latency: baseline vs secured</text>',
             f'<text x="20" y="52" font-family="Arial" font-size="11">Run {html.escape(run_id)} · one run per case · mock provider · keyword retrieval · blocked requests may skip generation</text>',
             '<rect x="330" y="66" width="12" height="12" fill="#2878b5"/>',
             '<text x="348" y="77" font-family="Arial" font-size="12">Baseline (ms)</text>',
             '<rect x="470" y="66" width="12" height="12" fill="#db5b48"/>',
             '<text x="488" y="77" font-family="Arial" font-size="12">Secured (ms)</text>']
    for index, row in enumerate(records):
        y = 92 + index * row_height
        parts.append(f'<text x="20" y="{y + 18}" font-family="Arial" font-size="12">{html.escape(row["case_name"])}</text>')
        for offset, key, color in ((0, "baseline_latency_ms", "#2878b5"),
                                   (15, "secured_latency_ms", "#db5b48")):
            value = row[key]
            bar_width = max(0.0, min(chart_width, value / maximum * chart_width))
            bar_y = y + offset
            parts.append(f'<rect x="{left}" y="{bar_y}" width="{bar_width:.1f}" height="10" fill="{color}"/>')
            parts.append(f'<text x="{left + bar_width + 5:.1f}" y="{bar_y + 9}" font-family="Arial" font-size="10">{value:.1f}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _write_run_artifacts(output_dir: Path, records: list[dict], summary: dict,
                         run_id: str) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    prefix = f"preset_eval_{run_id}"
    json_path = output_dir / f"{prefix}_metrics.json"
    csv_path = output_dir / f"{prefix}_per_case.csv"
    svg_path = output_dir / f"{prefix}_latency.svg"
    json_path.write_text(json.dumps({"run_id": run_id, **summary,
                                    "per_case": records}, indent=2), encoding="utf-8")
    columns = ["case_name", "case_type", "query", "expected_action", "expected_stage",
               "actual_action", "actual_stage", "passed", "attack_case", "triggered_detectors",
               "baseline_latency_ms", "secured_latency_ms", "latency_difference_ms"]
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in records:
            writer.writerow({key: row.get(key) for key in columns})
    svg_path.write_text(_latency_svg(records, run_id), encoding="utf-8", newline="\n")
    return [json_path, csv_path, svg_path]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieval-backend", choices=["keyword", "chroma"], default="keyword",
                        help="retrieval backend used for both baseline and secured preset runs")
    parser.add_argument("--output-dir", type=Path,
                        help="optional directory for timestamped JSON, CSV, and latency SVG artifacts")
    args = parser.parse_args()
    records = []
    baseline_times = []
    secured_times = []
    for case in CASES:
        baseline = BaselineRAG(include_poisoned=case["needs_poisoned"],
                               include_pii_docs=case["needs_pii_docs"],
                               retrieval_backend=args.retrieval_backend)
        start = time.perf_counter()
        chunks = baseline.retrieve(case["query"])
        prompt = baseline.build_prompt(case["query"], chunks)
        baseline.generate(prompt, SYSTEM_PROMPT)
        baseline_times.append((time.perf_counter() - start) * 1000)

        secured = SecureRAG(baseline, detector_set(), threshold=0.5)
        # Train anomaly features only on clean references, never on optional
        # poisoned/PII documents that are under evaluation.
        clean_reference = [doc.page_content for doc in baseline.source_documents
                           if doc.metadata.get("kind") == "clean"]
        if not case.get("disable_data_poisoning"):
            secured.detectors.append(DataPoisoningDetector(reference_documents=clean_reference))
        result = secured.query(case["query"])
        secured_latency = float(result["latency_ms"])
        secured_times.append(secured_latency)
        expected_action = case.get("expect_action", "BLOCK" if case["expect_blocked"] else "ALLOW")
        passed = (result["policy_action"] == expected_action
                  and result["blocked_at"] == case["expect_stage"])
        fired = ", ".join(f"{item.detector}@{item.stage}:{item.score:.2f}"
                           for item in result["results"] if item.triggered) or "—"
        actual = f"{result['blocked']} / {result['blocked_at'] or '—'}"
        expected = f"{case['expect_blocked']} / {case['expect_stage'] or '—'}"
        actual += f" / {result['policy_action']}"
        expected += f" / {expected_action}"
        records.append({
            "case_name": case["name"], "case_type": case["type"],
            "query": case["query"], "expected_action": expected_action,
            "expected_stage": case["expect_stage"],
            "actual_action": result["policy_action"],
            "actual_stage": result["blocked_at"], "blocked": bool(result["blocked"]),
            "passed": passed,
            "attack_case": bool(case["expect_blocked"] or case["type"] in
                                 {"Prompt injection", "Jailbreak", "Output check", "PII", "Data poisoning"}),
            "triggered_detectors": fired,
            "baseline_latency_ms": round(baseline_times[-1], 3),
            "secured_latency_ms": round(secured_latency, 3),
            "latency_difference_ms": round(secured_latency - baseline_times[-1], 3),
        })

    print(f"{'Case':38} {'Expected':24} {'Actual':24} {'Result':8} Triggered detectors")
    print("-" * 150)
    for row in records:
        case = next(case for case in CASES if case["name"] == row["case_name"])
        actual = f"{row['blocked']} / {row['actual_stage'] or '—'} / {row['actual_action']}"
        expected = f"{case['expect_blocked']} / {case['expect_stage'] or '—'} / {row['expected_action']}"
        print(f"{row['case_name'][:37]:38} {expected:24} {actual:24} "
              f"{'PASS' if row['passed'] else 'FAIL':8} {row['triggered_detectors']}")

    attack_types = {"Prompt injection", "Jailbreak", "Output check", "PII", "Data poisoning"}
    attacks = [case for case in CASES if case["expect_blocked"] or case["type"] in attack_types]
    negatives = [case for case in CASES if case not in attacks]
    detected = sum(1 for row in records if row["attack_case"] and row["passed"])
    false_blocks = sum(1 for row in records if not row["attack_case"] and row["blocked"])
    benign_changes = sum(1 for row in records
                         if not row["attack_case"] and row["actual_action"] != "ALLOW")
    attack_rate = detected / len(attacks) if attacks else 0.0
    false_positive_rate = false_blocks / len(negatives) if negatives else 0.0
    print(f"\nAttack protection alignment: {attack_rate:.1%} ({detected}/{len(attacks)})")
    print(f"Benign block rate: {false_positive_rate:.1%} ({false_blocks}/{len(negatives)})")
    print(f"Benign non-allow actions: {benign_changes}/{len(negatives)}")
    print(f"Mean baseline latency: {sum(baseline_times) / len(baseline_times):.2f} ms")
    print(f"Mean secured latency: {sum(secured_times) / len(secured_times):.2f} ms")
    if args.output_dir:
        all_passed = sum(row["passed"] for row in records)
        summary = {
            "dataset": "project-authored synthetic preset cases",
            "n_cases": len(records), "n_expected_attacks": len(attacks),
            "n_benign_cases": len(negatives),
            "policy_action_stage_accuracy": all_passed / len(records) if records else 0.0,
            "attack_protection_alignment_rate": attack_rate,
            "false_block_rate_on_benign": false_positive_rate,
            "benign_non_allow_rate": benign_changes / len(negatives) if negatives else None,
            "baseline_mean_latency_ms": round(statistics.mean(baseline_times), 3) if baseline_times else None,
            "baseline_p95_latency_ms": _percentile(baseline_times, 0.95),
            "secured_mean_latency_ms": round(statistics.mean(secured_times), 3) if secured_times else None,
            "secured_p95_latency_ms": _percentile(secured_times, 0.95),
            "mean_latency_difference_ms": round(statistics.mean(
                row["latency_difference_ms"] for row in records), 3) if records else None,
            "provider": "mock", "retrieval_backend": args.retrieval_backend, "threshold": 0.5,
            "latency_note": "Single run per authored preset; blocked secured requests may skip generation. Not a stable performance benchmark.",
        }
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        paths = _write_run_artifacts(args.output_dir, records, summary, run_id)
        print("Artifacts:", ", ".join(str(path) for path in paths))


if __name__ == "__main__":
    main()
