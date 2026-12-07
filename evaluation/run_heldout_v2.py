"""Freeze a pre-run manifest, then run one held-out configuration at a time.

This command refuses to run until blinded labels have been adjudicated and locked.
Each configuration/phase is recorded before invoking the detector harness.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "evaluation" / "heldout_v2" / "heldout_v2_lock.json"
DATASET = ROOT / "data" / "evaluation_dataset_v1_5_0.jsonl"
RESULTS = ROOT / "results"
DETECTORS = ["detectors/prompt_injection.py", "detectors/jailbreak.py", "detectors/pii.py",
             "detectors/output_checks.py", "detectors/data_poisoning.py", "risk_engine.py",
             "policy_engine.py"]
TASKS = ["prompt_injection", "jailbreak", "pii", "output_safety", "data_poisoning"]
MODES = {
    "rules": ("rules", "rules"),
    "deberta": ("deberta", "model"),
    "combined": ("combined", "combined"),
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    result = subprocess.run(["git", "-c", f"safe.directory={ROOT.as_posix()}", *args],
                            cwd=ROOT, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def load_locked() -> tuple[dict, str]:
    if not LOCK.exists() or not DATASET.exists():
        raise SystemExit("No locked labels found. Complete independent annotation/adjudication first.")
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    if lock.get("labels_locked") is not True or lock.get("detectors_run_before_lock") is not False:
        raise SystemExit("Label lock is invalid or indicates a pre-lock detector run.")
    digest = sha(DATASET)
    if digest != lock.get("dataset_sha256"):
        raise SystemExit("Locked dataset SHA-256 mismatch; held-out evaluation is prohibited.")
    if git("rev-parse", "HEAD") != lock.get("frozen_base_commit"):
        raise SystemExit("Git HEAD differs from the label-lock commit; use the frozen commit checkout.")
    current = {name: sha(ROOT / name) for name in DETECTORS}
    if current != lock.get("detector_source_sha256_at_label_lock"):
        raise SystemExit("A detector/policy source hash changed after label lock; retire this held-out set.")
    if lock.get("threshold_tau") != 0.5:
        raise SystemExit("Locked operating threshold is not tau=0.50.")
    return lock, digest


def create_run(lock: dict, dataset_sha: str) -> Path:
    RESULTS.mkdir(exist_ok=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = RESULTS / f"heldout_v2_{run_id}"
    folder.mkdir(exist_ok=False)
    (folder / "data").mkdir()
    (folder / "figures").mkdir()
    prior = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "data").glob("eval_*") if p.is_file())
    manifest = {
        "run_id": run_id, "state": "PRE_RUN_FROZEN", "created_utc": datetime.now(timezone.utc).isoformat(),
        "frozen_base_commit": lock["frozen_base_commit"], "threshold_tau": 0.50,
        "dataset_path": str(DATASET.relative_to(ROOT)), "dataset_sha256": dataset_sha,
        "policy_scenarios_sha256": lock["policy_scenarios_sha256"],
        "detector_source_sha256": lock["detector_source_sha256_at_label_lock"],
        "model_revisions": lock["models"],
        "annotation": {"label_method": lock["label_method"],
                       "limitation": lock["annotation_limitation"]},
        "python": sys.version, "platform": platform.platform(), "processor": platform.processor(),
        "commands": [], "attempts": [], "prior_artifact_files": prior,
        "environment_note": "No API secrets copied into manifest; detector evaluation does not use an LLM provider.",
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (folder / "data" / "previous_results_snapshot.json").write_text(
        json.dumps({"files": prior, "note": "Read-only snapshot index; original artifacts remain untouched."}, indent=2),
        encoding="utf-8")
    return folder


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["validation", "heldout_v2"], required=True)
    parser.add_argument("--mode", choices=sorted(MODES), required=True)
    parser.add_argument("--run-dir", type=Path, help="Existing run folder; required after initialization.")
    parser.add_argument("--initialize", action="store_true", help="Create unique output folder and pre-run manifest only.")
    args = parser.parse_args()
    lock, dataset_sha = load_locked()
    if args.initialize:
        if args.run_dir:
            parser.error("--initialize cannot be combined with --run-dir")
        print(create_run(lock, dataset_sha))
        return 0
    if not args.run_dir:
        parser.error("provide --run-dir from the initialization command")
    run_dir = args.run_dir.resolve()
    if run_dir.parent != RESULTS.resolve() or not run_dir.name.startswith("heldout_v2_"):
        raise SystemExit("run directory must be a newly initialized results/heldout_v2_<run_id> folder")
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("state") not in {"PRE_RUN_FROZEN", "RUNNING"}:
        raise SystemExit("manifest is not in a runnable state")
    if manifest.get("dataset_sha256") != dataset_sha or manifest.get("frozen_base_commit") != git("rev-parse", "HEAD"):
        raise SystemExit("pre-run manifest no longer matches the locked dataset or commit")
    key = f"{args.phase}:{args.mode}"
    if any(item.get("key") == key for item in manifest["attempts"]):
        raise SystemExit(f"configuration already attempted: {key}; no reruns on heldout_v2")
    if args.phase == "heldout_v2":
        required_validation = {f"validation:{mode}" for mode in MODES}
        completed_validation = {item["key"] for item in manifest["attempts"]
                                if item.get("status") == "COMPLETED"}
        missing = required_validation - completed_validation
        if missing:
            raise SystemExit("run all three validation configurations before heldout_v2: " +
                             ", ".join(sorted(missing)))
    injection, jailbreak = MODES[args.mode]
    dataset = DATASET if args.phase == "heldout_v2" else ROOT / "data" / "evaluation_dataset_v1_4_0.jsonl"
    split = "heldout_v2" if args.phase == "heldout_v2" else "validation"
    out = run_dir / "raw" / key.replace(":", "_")
    out.mkdir(parents=True, exist_ok=False)
    command = [sys.executable, "-B", str(ROOT / "run_evaluation.py"), "--dataset", str(dataset), "--split", split,
               "--threshold", "0.50", "--injection-mode", injection, "--jailbreak-mode", jailbreak,
               "--output-dir", str(out)]
    for task in TASKS:
        command.extend(["--task", task])
    entry = {"key": key, "status": "STARTED", "started_utc": datetime.now(timezone.utc).isoformat(),
             "command": command}
    manifest["attempts"].append(entry)
    manifest["commands"].append(command)
    manifest["state"] = "RUNNING"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    env = os.environ.copy()
    env["HF_HUB_OFFLINE"] = "1"
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    (out / "stdout.log").write_text(process.stdout, encoding="utf-8")
    (out / "stderr.log").write_text(process.stderr, encoding="utf-8")
    entry["finished_utc"] = datetime.now(timezone.utc).isoformat()
    entry["exit_code"] = process.returncode
    entry["status"] = "COMPLETED" if process.returncode == 0 else "FAILED_RECORDED"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({"key": key, "status": entry["status"], "raw_output": str(out)}, indent=2))
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
