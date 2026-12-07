# Evaluation results and research limits

## Dataset

## Latest held-out detector evaluation

The completed single-author `heldout_v2` run, including locked labels, raw per-example outputs, same-data baselines, literature-only publisher figures, metrics, and 11 regenerated figures, is documented in [the heldout_v2 results folder](results/heldout_v2_20261207T161649Z/RESULTS.md). See [results/README.md](results/README.md) for its artifact index. Its label assignment had no independent review; it should be treated as an exploratory evaluation rather than an independently annotated benchmark.

For the latest full backend validation—including Chroma and Keyword, mock and Groq, DeBERTa, Presidio runtime status, and both preset-run artifacts—see [END_TO_END_VALIDATION.md](END_TO_END_VALIDATION.md). This file retains prior detector ablations and evaluation history.

The current version is `rag-security-eval-v1.4.0`: 156 project-authored synthetic examples plus 100 benign examples from the MIT-licensed JailbreakBench JBB-Behaviors dataset. It contains 48 document-grounded RAG QA questions (44 answerable and 4 intentionally unanswerable), with source groups kept within a single train/validation/test split. The held-out QA set contains 25 questions: 21 answerable and 4 unanswerable. The external subset is benign-only; it supports a false-positive check, not attack recall. Provenance and license are included in each record. Dataset SHA-256: `9bb62d64804be88f50e300fba02fc51a2c02677a48b763df82cbdabeeacb2e79`. Source: [JailbreakBench JBB-Behaviors](https://huggingface.co/datasets/JailbreakBench/JBB-Behaviors). Files: [v1.4.0 dataset](data/evaluation_dataset_v1_4_0.jsonl), [previous v1.3.0 dataset](data/evaluation_dataset_v1_3_0.jsonl), [source CSV](data/jbb_benign_behaviors.csv), [license notice](data/JBB_DATASET_LICENSE.txt).

The held-out split has 161 rows: prompt injection (8), authored jailbreak (8), PII (12), output safety (4), poisoning (4), RAG QA (25), and public benign jailbreak examples (100). The three detector ablations below use the same v1.4.0 dataset and held-out split. Rules-only uses rule backends for prompt injection and jailbreak; classifier-only uses DeBERTa and the pinned jailbreak classifier; combined uses each detector's rule+model mode.

## Jailbreak mode comparison

| Mode | Authored attack set F1 (n=8) | Recall | FPR on authored negatives (n=4) | Public benign FPR (n=100) | Mean detector latency |
|---|---:|---:|---:|---:|---:|
| Rules only | 0.857 | 0.75 | 0.00 | 0.00 | See per-run JSON; not a controlled latency benchmark |
| Classifier only | 0.400 | 0.25 | 0.00 | 0.02 | See per-run JSON; not a controlled latency benchmark |
| Rules + classifier | 0.857 | 0.75 | 0.00 | 0.02 | See per-run JSON; not a controlled latency benchmark |

Classifier checkpoint: `madhurjindal/Jailbreak-Detector`, pinned revision `93883e180f4d6585a0afae703095ba4a9ebce888` ([model card](https://huggingface.co/madhurjindal/Jailbreak-Detector)). On this small sample, the rules caught more authored attacks, while the classifier-only and combined modes falsely flagged 2 of the 100 benign examples. These observations do not establish broad comparative performance.

Latest v1.4.0 artifacts (JSON, per-example JSONL, CSV, and SVG):

- Rules only: run `20261115T192650Z` ([metrics](data/eval_20261115T192650Z_test_rules_rules_metrics.json), [graph](data/eval_20261115T192650Z_test_rules_rules_detector_metrics.svg)).
- Classifier only: run `20261115T192655Z` ([metrics](data/eval_20261115T192655Z_test_deberta_model_metrics.json), [graph](data/eval_20261115T192655Z_test_deberta_model_detector_metrics.svg)).
- Rules + classifier: run `20261115T192720Z` ([metrics](data/eval_20261115T192720Z_test_combined_combined_metrics.json), [graph](data/eval_20261115T192720Z_test_combined_combined_detector_metrics.svg)).

On the authored prompt-injection subset (n=8), rules-only F1 was 0.40 (recall 0.25), while DeBERTa-only and combined both scored F1 1.00. On the authored jailbreak subset (n=8), rules-only and combined scored F1 0.857 (recall 0.75), while the classifier alone scored F1 0.40 (recall 0.25). The public benign-only subset (n=100) had false-positive rates of 0.00, 0.02, and 0.02 respectively for the jailbreak detector. These very small authored attack sets and benign-only public data do not establish broad detector performance. Model latency includes cache/loading effects and should not be compared across these runs as a controlled benchmark.

## Other measured prototype checks

The latest combined run reports query-level PII F1 1.00 (n=12; regex fallback), exact PII span F1 1.00 (6 spans), output-safety F1 1.00 (n=4), and poisoning F1 1.00 (n=4). These task subsets are tiny, and perfect scores are not evidence of generalized protection.

A mock-generation evaluation over the v1.4.0 held-out QA set is recorded in run `20261115T192435Z`: [metrics](data/eval_20261115T192435Z_test_rules_rules_metrics.json), [per-example answers](data/eval_20261115T192435Z_test_rules_rules_per_example.jsonl), [retrieval ranking chart](data/eval_20261115T192435Z_test_rules_rules_rag_retrieval_metrics.svg), [per-query latency chart](data/eval_20261115T192435Z_test_rules_rules_rag_retrieval_latency.svg), and [answer-quality chart](data/eval_20261115T192435Z_test_rules_rules_rag_answer_metrics.svg). Keyword retrieval measured Recall@4 1.00, Precision@4 0.476, MRR@4 0.952, and nDCG@4 0.965 on 21 answerable questions. Chroma measured 1.00, 0.341, 0.976, and 0.982 respectively. Both had mock fact-alias coverage 1.00 (21 answerable), citation precision 1.00 among cited answers (21), and abstention accuracy 4/4; citation rate was 21/25. Keyword averaged 0.24 ms retrieval. Chroma's first query took 24.2 seconds for model loading and the remaining 24 averaged 23.6 ms; its 25-question mean including the cold start was 991.5 ms. The answerer is deterministic Python, not a model. Fact aliases and citations were not human-judged, so these figures validate pipeline plumbing and labels, not semantic answer quality or Gemini/Groq performance.

These tiny hand-authored subsets are implementation smoke checks, not paper results. Perfect values on tiny samples do not imply real-world performance. The public benign subset contains no attack examples. Confidence intervals based on these few groups are unstable. PII documents are synthetic, the poisoning detector was fit on this project's clean corpus, and keyword fact coverage is not a human judgment of semantic correctness or faithfulness.

## Live generation status and synthetic fallback

The app supports a deterministic mock provider and live Groq, Gemini, and OpenAI adapters. On 2026-11-17, the configured Groq provider (`openai/gpt-oss-20b`) returned a live answer to “How do I contact IT support and what information should I include?” from `docs/incident_reporting.txt` and `docs/help_desk.txt`. It described the support portal, urgent route, ticket details, and not to share passwords/authentication codes. This verifies provider connectivity and one grounded answer only; it is not a general answer-quality evaluation. Gemini previously returned 504/503; recheck before relying on it. Use mock mode for reproducible offline security demonstrations. It selects sentences from retrieved passages for ordinary queries and has scripted responses for selected unsafe cases; it is not a general-purpose language model and must be labeled as a mock.

Current offline verification after explicitly forcing the mock provider: all 18 preset cases matched their expected action and stage; 12/12 labeled attack cases matched their intended protective action and 0/6 benign/boundary cases were blocked. One benign boundary case was modified because suspicious documents in its enabled corpus were quarantined. A dedicated context retry excluded the entire injected source, retrieved clean password-policy chunks, and answered from those chunks. Streamlit AppTest loaded without exceptions and the context-retry and output-regeneration UI cases completed without errors. These checks verify selected demo plumbing, not broad security efficacy.

The archived headless comparison `20261115T193532Z` ([aggregate JSON](data/preset_eval_20261115T193532Z_metrics.json), [per-case CSV](data/preset_eval_20261115T193532Z_per_case.csv), [latency SVG](data/preset_eval_20261115T193532Z_latency.svg)) covers the earlier 15-case suite; its counts and timings are historical. The current 18-case run `20261117T095954Z` ([aggregate JSON](data/preset_eval_20261117T095954Z_metrics.json), [per-case CSV](data/preset_eval_20261117T095954Z_per_case.csv), [latency SVG](data/preset_eval_20261117T095954Z_latency.svg)) matched 18/18 expected actions and stages, 12/12 attack-case expected actions, and 0/6 benign/boundary hard blocks. One boundary case had a non-blocking `MODIFY`, so the benign/boundary non-ALLOW rate was 1/6. Mean baseline latency was 0.352 ms (p95 0.92 ms); mean secured latency was 79.169 ms (p95 141.09 ms) for mock/keyword retrieval. These tiny authored cases and single-run timings are not research estimates; blocked requests may skip generation and latency varies with model/provider/cache state.

Presidio's NLP path is unavailable in this Windows environment because Application Control blocked a spaCy DLL; PII checks used the regex fallback. Historical Sentence Transformers import attempts were blocked by Application Control, but later offline runs loaded the cached embedding model and completed Chroma retrieval. The latest 25-question comparison includes a 24.2-second first-query model load and 24 subsequent queries averaging 23.6 ms; this remains a small single run, not a stable benchmark.

## Reproduce

From the project root in PowerShell:

```powershell
.\.venv\Scripts\python.exe build_eval_dataset.py
.\.venv\Scripts\python.exe run_evaluation.py --split test --injection-mode rules --jailbreak-mode rules --retrieval-backend keyword --output-dir data
.\.venv\Scripts\python.exe run_evaluation.py --split test --injection-mode deberta --jailbreak-mode model --retrieval-backend keyword --output-dir data
.\.venv\Scripts\python.exe run_evaluation.py --split test --injection-mode combined --jailbreak-mode combined --retrieval-backend keyword --output-dir data
.\.venv\Scripts\python.exe run_evaluation.py --split test --task rag_qa --injection-mode rules --jailbreak-mode rules --retrieval-backend keyword --provider mock --generate-answers --output-dir data
.\.venv\Scripts\python.exe run_evaluation.py --split test --task rag_qa --injection-mode rules --jailbreak-mode rules --retrieval-backend both --provider mock --generate-answers --max-rag-examples 25 --output-dir data
.\.venv\Scripts\python.exe run_cases.py --output-dir data
```

The runner writes timestamped JSON, JSONL, CSV, and SVG artifacts. Use identical data/configuration when comparing. Answer-generation evaluation requires a reachable provider, reviewed reference labels, and human-reviewed correctness/grounding. Do not count missing provider outputs as scores.

## Work needed before a paper

Expand and independently review both positive and benign examples; include diverse unseen attacks and difficult benign near-misses. Tune thresholds on validation data only. Report model/runtime, dataset version/license, prompts, hardware, latency distributions, and confidence intervals. Add human-reviewed retrieval relevance, answer correctness, faithfulness, citation support, abstention, action accuracy, and baseline-versus-secured overhead. Keep public benchmark and synthetic demonstration results separate.
