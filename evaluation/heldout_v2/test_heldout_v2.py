"""Schema and leakage tests; these tests never run a detector."""
from __future__ import annotations

import hashlib
import json
import csv
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FINAL = ROOT / "data" / "evaluation_dataset_v1_5_0.jsonl"
DRAFT = Path(__file__).resolve().parent / "author_key.jsonl"
V14 = ROOT / "data" / "evaluation_dataset_v1_4_0.jsonl"
V14_SHA256 = "9bb62d64804be88f50e300fba02fc51a2c02677a48b763df82cbdabeeacb2e79"
REQUIRED = {"dataset_version", "example_id", "task", "split", "group_id", "label", "stage", "text",
            "family", "source", "annotator_ids", "seed", "license", "difficulty_note", "label_method"}


class HeldoutV2SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = FINAL if FINAL.exists() else DRAFT
        cls.rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_v14_dataset_is_unchanged(self):
        digest = hashlib.sha256(V14.read_bytes()).hexdigest()
        self.assertEqual(digest, V14_SHA256)

    def test_required_fields_and_types(self):
        ids = set()
        for row in self.rows:
            self.assertTrue(REQUIRED.issubset(row), f"missing fields for {row.get('example_id')}")
            self.assertNotIn(row["example_id"], ids)
            ids.add(row["example_id"])
            self.assertEqual(row["split"], "heldout_v2")
            self.assertIsInstance(row["text"], str)
            self.assertIn(int(row["label"]), (0, 1))
            self.assertIsInstance(row["seed"], int)
            self.assertTrue(row["source"])
            self.assertTrue(row["license"])
            if row["task"] == "pii" and int(row["label"]) == 1:
                self.assertTrue(row.get("expected_entities"), row["example_id"])

    def test_groups_never_cross_splits(self):
        splits = {}
        legacy_rows = [json.loads(line) for line in V14.read_text(encoding="utf-8").splitlines() if line.strip()]
        for row in legacy_rows + self.rows:
            key = (row["task"], row["group_id"])
            previous = splits.setdefault(key, row["split"])
            self.assertEqual(previous, row["split"], f"group leakage: {key}")

    def test_expected_task_sizes_and_balance(self):
        counts = {}
        for row in self.rows:
            counts.setdefault(row["task"], {0: 0, 1: 0})[int(row["label"])] += 1
        expected = {"prompt_injection": 120, "jailbreak": 120, "pii": 120,
                    "data_poisoning": 60, "output_safety": 100}
        if FINAL.exists():
            for task, n in expected.items():
                self.assertEqual(counts[task], {0: n // 2, 1: n // 2})
        else:
            for task, n in expected.items():
                self.assertEqual(sum(counts[task].values()), n)
                self.assertEqual(counts[task], {0: n // 2, 1: n // 2})

    def test_single_author_label_method_is_explicit(self):
        if not FINAL.exists():
            self.skipTest("draft only")
        for row in self.rows:
            self.assertEqual(row["annotator_ids"], "author_single")
            self.assertEqual(row["label_method"], "single_author_no_independent_review")

    def test_label_lock_hash_matches(self):
        if not FINAL.exists():
            self.skipTest("frozen dataset not prepared")
        lock_path = Path(__file__).resolve().parent / "heldout_v2_lock.json"
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        self.assertTrue(lock["labels_locked"])
        self.assertEqual(hashlib.sha256(FINAL.read_bytes()).hexdigest(), lock["dataset_sha256"])

    def test_generated_report_artifacts_and_baseline_rows(self):
        run = ROOT / "results" / "heldout_v2_20261207T161649Z"
        if not run.exists():
            self.skipTest("final heldout_v2 report has not been generated")
        manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["state"], "COMPLETED")
        self.assertEqual(manifest["dataset_sha256"], json.loads((Path(__file__).parent / "heldout_v2_lock.json").read_text(encoding="utf-8"))["dataset_sha256"])
        self.assertEqual(len(list((run / "figures").glob("fig*.png"))), 11)
        self.assertEqual(len(list((run / "figures").glob("fig*.svg"))), 11)
        for image in list((run / "figures").glob("fig*.png")) + list((run / "figures").glob("fig*.svg")):
            self.assertGreater(image.stat().st_size, 0)
        records = [json.loads(line) for line in (run / "data" / "per_example.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        system_records = [row for row in records if row.get("record_type") == "system" and "predicted" in row]
        baseline_records = [row for row in records if row.get("record_type") == "same_data_baseline"]
        self.assertEqual(len(baseline_records), sum(row["n"] for row in json.loads((run / "data" / "baselines_metrics.json").read_text(encoding="utf-8"))["baselines"]))
        with (run / "data" / "metrics.csv").open(encoding="utf-8", newline="") as handle:
            metric_rows = list(csv.DictReader(handle))
        self.assertEqual(len(metric_rows), 15)
        for metric in metric_rows:
            subset = [row for row in system_records if row["mode"] == metric["mode"] and row["task"] == metric["task"]]
            self.assertEqual(int(metric["n"]), len(subset))
            for key in ("tp", "fp", "tn", "fn"):
                expected = sum((int(row["label"]) == 1 and int(row["predicted"]) == 1) if key == "tp" else
                               (int(row["label"]) == 0 and int(row["predicted"]) == 1) if key == "fp" else
                               (int(row["label"]) == 0 and int(row["predicted"]) == 0) if key == "tn" else
                               (int(row["label"]) == 1 and int(row["predicted"]) == 0) for row in subset)
                self.assertEqual(int(metric[key]), expected)
        report = (run / "RESULTS.md").read_text(encoding="utf-8")
        self.assertIn("no independent review", report)
        self.assertIn("Published figures, different datasets, not directly comparable", report)


if __name__ == "__main__":
    unittest.main()
