"""Freeze the author-labeled draft as heldout_v2 before detector execution."""
from __future__ import annotations

import hashlib
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCE = HERE / "author_key.jsonl"
DATASET = ROOT / "data" / "evaluation_dataset_v1_5_0.jsonl"
LOCK = HERE / "heldout_v2_lock.json"
POLICY = HERE / "policy_scenarios_v2.jsonl"
DETECTOR_FILES = ["detectors/prompt_injection.py", "detectors/jailbreak.py", "detectors/pii.py",
                  "detectors/output_checks.py", "detectors/data_poisoning.py", "risk_engine.py",
                  "policy_engine.py"]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    if DATASET.exists() or LOCK.exists() or POLICY.exists():
        raise SystemExit("Refusing to overwrite an existing v1.5 dataset, lock, or policy file.")
    rows = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [row.get("example_id") for row in rows]
    if len(ids) != 551 or len(set(ids)) != len(ids):
        raise SystemExit(f"Expected 551 unique draft cases, found {len(ids)}.")
    for row in rows:
        if row.get("split") != "heldout_v2" or row.get("label") not in (0, 1):
            raise SystemExit(f"Invalid held-out split or label in {row.get('example_id')}.")
        row["dataset_version"] = "rag-security-eval-v1.5.0"
        row["annotator_ids"] = "author_single"
        row["label_method"] = "single_author_no_independent_review"
    by_task = Counter(row["task"] for row in rows)
    detector_rows = [row for row in rows if row["task"] != "policy_scenario"]
    groups = {}
    for row in detector_rows:
        key = (row["task"], row["group_id"])
        prior = groups.setdefault(key, row["split"])
        if prior != row["split"]:
            raise SystemExit(f"group_id leakage: {key}")

    dataset_bytes = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                            for row in rows).encode("utf-8")
    policy_rows = [row for row in rows if row["task"] == "policy_scenario"]
    policy_bytes = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                           for row in policy_rows).encode("utf-8")
    git_prefix = ["git", "-c", f"safe.directory={ROOT.as_posix()}"]
    commit = subprocess.run([*git_prefix, "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True, check=True).stdout.strip()
    detector_hashes = {name: digest((ROOT / name).read_bytes()) for name in DETECTOR_FILES}
    manifest = {
        "labels_locked": True,
        "label_method": "single_author_no_independent_review",
        "annotation_limitation": "Labels were assigned by a project author; no independent review, kappa, or adjudication.",
        "dataset_version": "rag-security-eval-v1.5.0",
        "dataset_path": str(DATASET.resolve()),
        "dataset_sha256": digest(dataset_bytes),
        "policy_scenarios_sha256": digest(policy_bytes),
        "frozen_base_commit": commit,
        "threshold_tau": 0.50,
        "git_worktree_status_at_label_lock": subprocess.run(
            [*git_prefix, "status", "--porcelain"], cwd=ROOT, capture_output=True,
            text=True, check=True).stdout.splitlines(),
        "detector_source_sha256_at_label_lock": detector_hashes,
        "models": {
            "prompt_injection": {"repo": "protectai/deberta-v3-base-prompt-injection-v2", "revision": "90c9989"},
            "jailbreak": {"repo": "madhurjindal/Jailbreak-Detector", "revision": "93883e180f4d6585a0afae703095ba4a9ebce888"},
        },
        "counts": dict(by_task),
        "source_manifest": str((HERE / "draft_manifest.json").resolve()),
        "locked_utc": datetime.now(timezone.utc).isoformat(),
        "detectors_run_before_lock": False,
    }
    # Place the dataset and lock durably before any runner can be invoked.
    DATASET.write_bytes(dataset_bytes)
    POLICY.write_bytes(policy_bytes)
    LOCK.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"labels_locked": True, "cases": len(rows),
                      "dataset_sha256": manifest["dataset_sha256"],
                      "frozen_base_commit": commit, "counts": dict(by_task),
                      "label_method": manifest["label_method"]}, indent=2))


if __name__ == "__main__":
    main()
