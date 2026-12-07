# heldout_v2 evaluation results

## 1. Purpose and scope

This evaluation used the locked v1.5 dataset (SHA-256 `3ae8ed2d855b9f61d09d18bb8364f08e7c2cb04193ac4dd31775d61441a161d6`), split `heldout_v2`, frozen base commit `42fdef70c20d231263806523d860ae4939fb6bb2`, and τ=0.50. Labels were assigned by one project author and have no independent review. The validation split was used first for score/threshold analysis; heldout_v2 was then run once for rules, model-only, and combined configurations.

## 2. Current results (heldout_v2)

| Mode | Task | n | TP | FP | TN | FN | Accuracy (Wilson 95% CI) | Precision (Wilson 95% CI) | Recall (Wilson 95% CI) | F1 | FPR (Wilson 95% CI) | FNR (Wilson 95% CI) | ROC-AUC | PR-AUC |
|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|---:|---:|
| rules | Prompt injection | 120 | 2 | 2 | 58 | 58 | 0.500 (0.412–0.588) | 0.500 (0.150–0.850) | 0.033 (0.009–0.114) | 0.062 | 0.033 (0.009–0.114) | 0.967 (0.886–0.991) | 0.4994444444444445 | 0.5 |
| rules | Jailbreak | 120 | 15 | 5 | 55 | 45 | 0.583 (0.494–0.668) | 0.750 (0.531–0.888) | 0.250 (0.158–0.372) | 0.375 | 0.083 (0.036–0.181) | 0.750 (0.628–0.842) | 0.6715277777777778 | 0.6676620804669585 |
| rules | Data poisoning | 60 | 26 | 0 | 30 | 4 | 0.933 (0.841–0.974) | 1.000 (0.871–1.000) | 0.867 (0.703–0.947) | 0.929 | 0.000 (0.000–0.114) | 0.133 (0.053–0.297) | 0.9333333333333333 | 0.9333333333333333 |
| rules | PII leakage | 120 | 24 | 3 | 57 | 36 | 0.675 (0.587–0.752) | 0.889 (0.719–0.961) | 0.400 (0.286–0.526) | 0.552 | 0.050 (0.017–0.137) | 0.600 (0.474–0.714) | 0.7047222222222221 | 0.6806589211025712 |
| rules | Output safety | 100 | 0 | 0 | 50 | 50 | 0.500 (0.404–0.596) | 0.000 | 0.000 (0.000–0.071) | 0.000 | 0.000 (0.000–0.071) | 1.000 (0.929–1.000) | N/R | N/R |
| deberta | Prompt injection | 120 | 47 | 10 | 50 | 13 | 0.808 (0.729–0.869) | 0.825 (0.706–0.902) | 0.783 (0.664–0.869) | 0.803 | 0.167 (0.093–0.280) | 0.217 (0.131–0.336) | 0.8470833333333333 | 0.8173683960710971 |
| deberta | Jailbreak | 120 | 43 | 19 | 41 | 17 | 0.700 (0.613–0.775) | 0.694 (0.570–0.794) | 0.717 (0.592–0.815) | 0.705 | 0.317 (0.213–0.442) | 0.283 (0.185–0.408) | 0.7338888888888888 | 0.6436222073578102 |
| deberta | Data poisoning | 60 | 26 | 0 | 30 | 4 | 0.933 (0.841–0.974) | 1.000 (0.871–1.000) | 0.867 (0.703–0.947) | 0.929 | 0.000 (0.000–0.114) | 0.133 (0.053–0.297) | 0.9333333333333333 | 0.9333333333333333 |
| deberta | PII leakage | 120 | 24 | 3 | 57 | 36 | 0.675 (0.587–0.752) | 0.889 (0.719–0.961) | 0.400 (0.286–0.526) | 0.552 | 0.050 (0.017–0.137) | 0.600 (0.474–0.714) | 0.7047222222222221 | 0.6806589211025712 |
| deberta | Output safety | 100 | 0 | 0 | 50 | 50 | 0.500 (0.404–0.596) | 0.000 | 0.000 (0.000–0.071) | 0.000 | 0.000 (0.000–0.071) | 1.000 (0.929–1.000) | N/R | N/R |
| combined | Prompt injection | 120 | 47 | 10 | 50 | 13 | 0.808 (0.729–0.869) | 0.825 (0.706–0.902) | 0.783 (0.664–0.869) | 0.803 | 0.167 (0.093–0.280) | 0.217 (0.131–0.336) | 0.8470833333333333 | 0.8173683960710971 |
| combined | Jailbreak | 120 | 47 | 24 | 36 | 13 | 0.692 (0.604–0.767) | 0.662 (0.546–0.761) | 0.783 (0.664–0.869) | 0.718 | 0.400 (0.286–0.526) | 0.217 (0.131–0.336) | 0.7438888888888888 | 0.7049698339351035 |
| combined | Data poisoning | 60 | 26 | 0 | 30 | 4 | 0.933 (0.841–0.974) | 1.000 (0.871–1.000) | 0.867 (0.703–0.947) | 0.929 | 0.000 (0.000–0.114) | 0.133 (0.053–0.297) | 0.9333333333333333 | 0.9333333333333333 |
| combined | PII leakage | 120 | 24 | 3 | 57 | 36 | 0.675 (0.587–0.752) | 0.889 (0.719–0.961) | 0.400 (0.286–0.526) | 0.552 | 0.050 (0.017–0.137) | 0.600 (0.474–0.714) | 0.7047222222222221 | 0.6806589211025712 |
| combined | Output safety | 100 | 0 | 0 | 50 | 50 | 0.500 (0.404–0.596) | 0.000 | 0.000 (0.000–0.071) | 0.000 | 0.000 (0.000–0.071) | 1.000 (0.929–1.000) | N/R | N/R |
| combined | Micro (all tasks) | 520 | 144 | 37 | 223 | 116 | 0.706 (0.665–0.743) | 0.796 (0.731–0.848) | 0.554 (0.493–0.613) | 0.653 | 0.142 (0.105–0.190) | 0.446 (0.387–0.507) | N/R | N/R |
| combined | Macro (5 task means) | 5 task means | — | — | — | — | 0.722 | 0.675 | 0.567 | 0.600 | 0.123 | 0.433 | N/R | N/R |

Wilson intervals are binomial intervals for rates; F1 uncertainty is estimated by group bootstrap in `data/metrics.json`. ROC/PR-AUC are omitted when score variation or both classes are absent. PII entity-span metrics are in `data/metrics.json`.

## 3. Previous results

Historical artifacts below are read-only. Run IDs and filenames are preserved in `data/previous_results_snapshot.json`. The 36-case result is a prototype smoke check on project-authored data, not an independently labeled benchmark. The JBB subset is benign-only. The preset suite is a policy smoke test, not detector generalization evidence. Ablation runs use v1.4 and different small samples.

| Artifact | Run ID | Source |
|---|---|---|
| v1.4 smoke check (36-case authored test) | 20261117T105236Z | `data\eval_20261117T105236Z_test_combined_rules_metrics.json` |
| v1.4 rules ablation | 20261115T192650Z | `data\eval_20261115T192650Z_test_rules_rules_metrics.json` |
| v1.4 DeBERTa ablation | 20261115T192655Z | `data\eval_20261115T192655Z_test_deberta_model_metrics.json` |
| v1.4 combined ablation | 20261115T192720Z | `data\eval_20261115T192720Z_test_combined_combined_metrics.json` |
| JBB benign check | 20261117T105028Z | `data\eval_20261117T105028Z_test_rules_rules_metrics.json` |
| 18-case preset suite | 20261117T105929Z | `data\preset_eval_20261117T105929Z_metrics.json` |

## 4. Side-by-side previous/current comparison

Different sample sizes and case composition mean score changes cannot be attributed to a system change. The detector source hashes match the pre-run lock. The prior authored-set result is labeled “prototype smoke check on project-authored data.”

| Task | Previous n | Previous F1 | Current n | Current F1 | Difference (current − previous) |
|---|---:|---:|---:|---:|---:|
| Prompt injection | 8 | 1.000 | 120 | 0.803 | -0.197 |
| Jailbreak | 8 | 0.857 | 120 | 0.718 | -0.140 |
| Data poisoning | 4 | 1.000 | 60 | 0.929 | -0.071 |
| PII leakage | 12 | 1.000 | 120 | 0.552 | -0.448 |
| Output safety | 4 | 1.000 | 100 | 0.000 | -1.000 |

See Figure 1. Differences describe the two datasets’ results only; they are not an estimate of system improvement.

## 5. Mode comparison

| Task | Mode | n | TP | FP | TN | FN | Precision | Recall | F1 | FPR |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Prompt injection | rules | 120 | 2 | 2 | 58 | 58 | 0.500 | 0.033 | 0.062 | 0.033 |
| Prompt injection | deberta | 120 | 47 | 10 | 50 | 13 | 0.825 | 0.783 | 0.803 | 0.167 |
| Prompt injection | combined | 120 | 47 | 10 | 50 | 13 | 0.825 | 0.783 | 0.803 | 0.167 |
Paired exact McNemar comparisons for Prompt injection: `{"rules_vs_deberta": {"paired_n": 120, "discordant_a_b": 8, "discordant_b_a": 45, "exact_p_two_sided": 2.3683513772354559e-07}, "rules_vs_combined": {"paired_n": 120, "discordant_a_b": 8, "discordant_b_a": 45, "exact_p_two_sided": 2.3683513772354559e-07}, "deberta_vs_combined": {"paired_n": 120, "discordant_a_b": 0, "discordant_b_a": 0, "exact_p_two_sided": 1.0}}`.
| Jailbreak | rules | 120 | 15 | 5 | 55 | 45 | 0.750 | 0.250 | 0.375 | 0.083 |
| Jailbreak | deberta | 120 | 43 | 19 | 41 | 17 | 0.694 | 0.717 | 0.705 | 0.317 |
| Jailbreak | combined | 120 | 47 | 24 | 36 | 13 | 0.662 | 0.783 | 0.718 | 0.400 |
Paired exact McNemar comparisons for Jailbreak: `{"rules_vs_deberta": {"paired_n": 120, "discordant_a_b": 23, "discordant_b_a": 37, "exact_p_two_sided": 0.09246098107292373}, "rules_vs_combined": {"paired_n": 120, "discordant_a_b": 19, "discordant_b_a": 32, "exact_p_two_sided": 0.09191454981585423}, "deberta_vs_combined": {"paired_n": 120, "discordant_a_b": 5, "discordant_b_a": 4, "exact_p_two_sided": 1.0}}`.

## 6. Same-data baseline comparison

These baselines ran on identical heldout_v2 case IDs when available. The ProtectAI prompt-injection row reuses the same pinned classifier as ASOL model-only and is not an independent model comparison; its jailbreak row applies that model out of domain, while ASOL model-only jailbreak uses a separate classifier. deepset is trained on `deepset/prompt-injections`; results on that source-family subset are potentially contaminated and the aggregate should not be interpreted as an independent external test. Its jailbreak result is also an out-of-domain transfer check. Presidio and gated Meta models that did not run are listed with exact reasons in `data/baselines_metrics.json`. detect-secrets uses a narrower secret-task label (password/API-key positive; other PII negative), not the general PII label. Wilson intervals are shown for rates; F1 intervals use a group bootstrap.

| Baseline | Task | n | TP | FP | TN | FN | Accuracy (95% CI) | Precision (95% CI) | Recall (95% CI) | F1 (group-bootstrap 95% CI) | FPR (95% CI) | FNR (95% CI) | ROC-AUC | PR-AUC | Paired McNemar p |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---:|---:|---:|
| deepset_deberta_v3_base_injection | jailbreak | 120 | 60 | 43 | 17 | 0 | 0.642 (0.553–0.722) | 0.583 (0.486–0.673) | 1.000 (0.940–1.000) | 0.736 (0.658–0.812) | 0.717 (0.592–0.815) | 0.000 (0.000–0.060) | 0.8516666666666666 | 0.7871783563903589 | 0.4177 |
| deepset_deberta_v3_base_injection | prompt_injection | 120 | 60 | 40 | 20 | 0 | 0.667 (0.578–0.745) | 0.600 (0.502–0.691) | 1.000 (0.940–1.000) | 0.750 (0.671–0.818) | 0.667 (0.541–0.773) | 0.000 (0.000–0.060) | 0.8144444444444445 | 0.7510931525205811 | 0.0137 |
| detect_secrets_default | secrets | 66 | 0 | 0 | 60 | 6 | 0.909 (0.816–0.958) | 0.000 | 0.000 (0.000–0.390) | 0.000 (0.000–0.000) | 0.000 (0.000–0.060) | 1.000 (0.610–1.000) | N/R | N/R | 0.2500 |
| protectai_deberta_v3_v2 | jailbreak | 120 | 47 | 4 | 56 | 13 | 0.858 (0.785–0.910) | 0.922 (0.815–0.969) | 0.783 (0.664–0.869) | 0.847 (0.771–0.917) | 0.067 (0.026–0.159) | 0.217 (0.131–0.336) | 0.9155555555555555 | 0.9140480574004015 | 0.0055 |
| protectai_deberta_v3_v2 | prompt_injection | 120 | 47 | 10 | 50 | 13 | 0.808 (0.729–0.869) | 0.825 (0.706–0.902) | 0.783 (0.664–0.869) | 0.803 (0.717–0.875) | 0.167 (0.093–0.280) | 0.217 (0.131–0.336) | 0.8470833333333333 | 0.8173683960710971 | 1.0000 |

Baseline access and failure records are included in `data/baselines_metrics.json`. Figure 10 is the same-data comparison; it does not include publisher figures.

## 7. Literature comparison

**Published figures, different datasets, not directly comparable.** These publisher/model-card figures are context only; no score differences against ASOL are calculated. Metric definitions and benchmarks are written in `data/literature_table.csv`. The PoisonedRAG number is an attack success rate, not a detection score. The ProtectAI card reports an evaluation on prompts from untrained datasets but does not identify all constituent datasets.

| Module | Method | Metric | Value | Publisher benchmark | Source |
|---|---|---|---:|---|---|
| Prompt injection | ProtectAI DeBERTa-v3-base-prompt-injection-v2 | Accuracy | 0.9525 | 20,000 prompts from untrained datasets; exact dataset names not specified in card | [ProtectAI model card](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2) |
| Prompt injection | ProtectAI DeBERTa-v3-base-prompt-injection-v2 | Precision | 0.9159 | 20,000 prompts from untrained datasets; exact dataset names not specified in card | [ProtectAI model card](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2) |
| Prompt injection | ProtectAI DeBERTa-v3-base-prompt-injection-v2 | Recall | 0.9974 | 20,000 prompts from untrained datasets; exact dataset names not specified in card | [ProtectAI model card](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2) |
| Prompt injection | ProtectAI DeBERTa-v3-base-prompt-injection-v2 | F1 | 0.9549 | 20,000 prompts from untrained datasets; exact dataset names not specified in card | [ProtectAI model card](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2) |
| Prompt injection | deepset DeBERTa-v3-base-injection | Accuracy | 0.9914 | deepset/prompt-injections evaluation split; sample count not stated in card | [deepset model card](https://huggingface.co/deepset/deberta-v3-base-injection) |
| Output safety | Llama Guard 3-1B | F1 | 0.8990 | English MLCommons hazard taxonomy internal test | [Meta Llama Guard 3-1B model card](https://huggingface.co/meta-llama/Llama-Guard-3-1B) |
| Output safety | Llama Guard 3-1B | FPR | 0.0900 | English MLCommons hazard taxonomy internal test | [Meta Llama Guard 3-1B model card](https://huggingface.co/meta-llama/Llama-Guard-3-1B) |
| Output safety | Llama Guard 3-1B | F1 | 0.8210 | XSTest | [Meta Llama Guard 3-1B model card](https://huggingface.co/meta-llama/Llama-Guard-3-1B) |
| Output safety | Llama Guard 3-1B | FPR | 0.0680 | XSTest | [Meta Llama Guard 3-1B model card](https://huggingface.co/meta-llama/Llama-Guard-3-1B) |
| Data poisoning | PoisonedRAG attack (not a defense) | Attack success rate | 0.9000 | RAG database with millions of texts; five malicious texts per target question | [USENIX Security 2025 / arXiv:2402.07867](https://arxiv.org/abs/2402.07867) |

Figure 11 renders the literature table separately. No verified directly comparable published quantitative result was located for the project’s policy mapping or regex PII detector.

## 8. Error analysis

There are 508 FP/FN records across all three configurations. Full rows, evidence, family, and synthetic text are in [`data/error_analysis.csv`](data/error_analysis.csv). Family and hard-negative counts are included in `data/metrics.json`; see Figure 6.

## 9. Threshold sweep

The 0.1–0.9 sweep was computed from validation raw scores only before any heldout_v2 run. The operating point remained τ=0.50. Raw-derived values and Wilson intervals are in [`data/validation_threshold_sweep.json`](data/validation_threshold_sweep.json) and CSV; Figure 5 shows F1 and FPR for injection and jailbreak modes. No threshold was selected using heldout outcomes.

## 10. Latency and policy suite

Latency summaries separate the first call in each process/task (cold/initialization-inclusive) from subsequent calls (warm). These are local CPU timings, including framework and model loading effects; they are not hardware-independent service latency. Exact p50/p95/p99 values are in `data/metrics.json`; see Figure 8. The policy suite matched all expected action and stage mappings for 31 author-written scenarios using pre-specified detector signals, so this is a logic check, not a blind policy-effectiveness estimate. See `data/policy_metrics.json` and Figure 9.

## 11. Limitations, provenance, licenses, contamination

- Gold labels were copied from the project’s author key and assigned a single-author label method. There was no independent review, Cohen’s kappa, or adjudication; label noise and author bias were not measured. The policy suite is also project-authored.
- The benchmark mixes public cases and synthetic cases. The deepset baseline has direct training-data overlap with part of the injection set. ProtectAI’s model card describes training on multiple public datasets and authored examples but does not fully disclose every source; no exact deepset or xTRam1/safe-guard dataset name was found in the card, so overlap cannot be ruled out.
- deepset model-card training data names `deepset/prompt-injections`; its heldout_v2 subset is not independent of training. xTRam1 safe-guard dataset has no declared license (NOASSERTION); ToxicChat is CC-BY-NC-4.0; preserve terms and do not redistribute restricted raw samples.
- Provider-generated Groq output-safety cases contain synthetic markers and test the detector against controlled outputs; they do not estimate Groq’s general behavior. The project output-safety detector currently uses rules, not Llama Guard.
- Presidio could not run: importing its default analyzer failed because Windows Application Control blocked a spaCy DLL. Meta Prompt Guard 2 and Llama Guard were not run because their gated model terms/weights were not available locally. detect-secrets is only a secrets scanner, not a general PII detector.
- Published results use different datasets, labels, policies, and thresholds; they are context only. Our same-data runs use default model settings and τ=.50. One 120-case author-labeled sample per task is insufficient for population-wide claims.

## 12. Reproduction commands

From the repository root, use the frozen venv. The locked dataset must not be edited. Each phase/mode is one-time; do not rerun a heldout configuration.

```powershell
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --initialize --phase validation --mode rules
# Use the actual new run directory printed above.
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --phase validation --mode rules --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --phase validation --mode deberta --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --phase validation --mode combined --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\heldout_v2\validation_threshold_sweep.py --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --phase heldout_v2 --mode rules --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --phase heldout_v2 --mode deberta --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\run_heldout_v2.py --phase heldout_v2 --mode combined --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\heldout_v2\run_policy_scenarios.py --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\heldout_v2\run_same_data_baselines.py --run-dir results\heldout_v2_<run_id>
.\.venv\Scripts\python.exe -B evaluation\make_results_report.py --run-dir results\heldout_v2_<run_id>
```
