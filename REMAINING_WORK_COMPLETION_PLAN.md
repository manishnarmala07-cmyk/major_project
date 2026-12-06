# Remaining Work Plan: Model-Backed Secure RAG and Research Evaluation

**Status:** Plan only. No application code, model configuration, dependencies, or evaluation data are changed by this document.

## 1. Target outcome

Complete the current prototype into a reproducible research system with:

1. A real, dynamic RAG answer generator (not the deterministic mock), invoked through a provider interface. Gemini can be added as a provider; the existing OpenAI path can remain available. Provider/model choice must be explicit in configuration and in every recorded run.
2. Model-backed, stage-appropriate security detectors, including a validated DeBERTa-v3 prompt-injection classifier and configured PII recognition, plus evaluated jailbreak and data-poisoning approaches.
3. A versioned, labeled evaluation dataset and a runner that stores raw per-example outcomes, computes defensible metrics, and produces tables and graphs for a paper.
4. A UI/demo that clearly distinguishes model-backed results, heuristic fallbacks, unavailable detectors, and mock runs.

“Complete” means the selected paths run reproducibly in the intended Windows environment and pass the acceptance gates below. It does not mean the system guarantees detection of every attack or is production-ready.

## 2. Current state to preserve

- Baseline pipeline: categorized fictional handbook, manifest validation, LangChain chunking, Sentence Transformers embeddings, persistent Chroma, keyword comparison backend, source-aware prompt construction, and a security-free baseline class.
- Security pipeline: pluggable middleware around the baseline; rule/heuristic prompt-injection, jailbreak, PII, output-safety, and poisoning checks; Risk Engine and Policy Engine with Allow/Modify/Redact/Block actions.
- Generation: deterministic Python mock is the default in the UI; an OpenAI API path already exists when mock mode is disabled. The mock is useful for stable plumbing and adversarial demonstrations, but it is not an LLM and cannot demonstrate open-ended Gemini-style answers.
- Optional adapters exist for DeBERTa, Presidio, perplexity, and OpenAI multi-agent review, but they have not all been installed, loaded, configured, or validated end-to-end. The current machine has previously reported Windows Application Control blocks for native ML DLLs; this must be resolved through an approved environment, never bypassed.
- Current 15 preset cases are hand-authored smoke cases. Their pass rate is not research accuracy and is not a defensible estimate of real-world false positives.

## 3. Architecture to complete

Keep the existing boundary between the security-free RAG core and optional middleware:

```text
Documents -> validate/parse -> chunk -> embed -> vector index
                                      |                 |
User query -> input checks -> retrieval/context checks -> generator provider
                                                   -> output checks
                       findings -> risk aggregation -> policy action -> answer/UI
```

Baseline and secured runs must use the same corpus version, retriever, prompt template, generator provider/model, generation parameters, and query. The secured path adds detector/policy calls. This lets evaluation attribute differences to security controls rather than unrelated pipeline changes.

## 4. Work phases and gates

### Phase 0 — Freeze a reproducible baseline and environment

- Record repository revision, Python version, OS, installed dependency versions, retrieval backend, corpus checksum, embedding model, current preset outputs, and current latency.
- Confirm which Python executable launches Streamlit and the case runner; standardize documented commands on the repository `.venv`.
- Validate that the approved environment can load Torch, Sentence Transformers, Chroma, Transformers, and required native libraries. Investigate Application Control blocks with the machine administrator/approved software policy; do not disable or evade the policy.
- Save one configuration snapshot for the mock baseline and one for the existing API provider.

**Gate:** A clean environment report and repeatable baseline run exist. If native model libraries cannot run on this machine, identify an approved alternative environment (for example, a permitted virtual machine or hosted research runner) before model integration.

### Phase 1 — Make generation genuinely dynamic

**Status:** Provider interface, Gemini/OpenAI adapters, UI selector, metadata, and local smoke checks are implemented. A live Gemini call is still pending a locally configured API key; see `PHASE1_GENERATION_PROVIDER_REPORT.md`.

- Define a small `Generator` interface with provider name, model ID, configuration, `generate()`, and structured error/usage metadata.
- Retain the mock provider for offline smoke tests and deliberately vulnerable demo fixtures. Rename its UI text so it cannot be mistaken for an LLM.
- Keep the existing OpenAI provider and add a Gemini API provider behind the same interface. Do not hard-code secrets; read provider credentials from environment variables or a local secrets store, exclude them from version control, and redact them from logs.
- Allow explicit provider/model selection. Log provider, model ID, prompt template version, temperature/decoding settings, latency, token usage, and errors with each evaluation run.
- Use the same selected generator configuration for baseline and secured paths. For security experiments, use deterministic/low-variance generation settings and retain raw answer artifacts in access-controlled evaluation output.
- Add answer instructions to ground claims in retrieved passages and cite source IDs. Show citations in the UI and flag unsupported/empty-context answers. A provider model can still hallucinate; source citations need evaluation.
- Add bounded timeout/retry handling, provider errors, rate-limit behavior, and a clear offline mode. A provider outage must not silently switch to the mock during a measured run.
- Add an evaluation-only option to choose whether source documents may be sent to an external provider. Show a clear warning/confirmation in the UI before transmitting corpus/query text externally; document data handling and avoid using sensitive real data without approval.

**Gate:** A novel question not represented by a canned case receives a composed answer from retrieved evidence through the selected LLM provider. A run record proves the provider/model used. Mock runs remain clearly labeled and separate from LLM results.

### Phase 2 — Complete and validate the prompt-injection model

- Select and pin the exact DeBERTa-v3 checkpoint/revision and license after reviewing model card, label schema, intended use, and supported Python/Torch/Transformers versions.
- Implement a lazy model adapter with explicit states: loaded, disabled, unavailable, or errored. Never report a model-backed finding if the adapter silently fell back to rules.
- Verify label-to-risk mapping using direct inspection of checkpoint labels and representative examples. Set max input length, truncation policy, device, batch size, and score semantics explicitly.
- Run classifier and rule detector independently and together on the same labeled examples. Preserve each raw score, backend, and evidence for ablations.
- Evaluate input and retrieved-context modes separately; include multilingual/obfuscated/indirect examples only if those are in scope and represented in the labeled set.
- Calibrate thresholds on a validation split, freeze them, then report final results on a held-out test split.

**Gate:** Model loads in the approved runtime; label mapping and threshold are documented; all examples produce backend/status metadata; held-out metrics and errors are stored. No unsupported “DeBERTa is active” claim in UI/docs when it did not load.

### Phase 3 — Complete remaining detectors with honest scope

**PII / Presidio**

- Pin Presidio packages and recognizers/NLP assets; define supported entity types, languages, allowlists, and masking format.
- Test input masking, context redaction, and output redaction with generated variants, overlapping spans, punctuation, line breaks, and multiple people. Add a test that verifies no raw value remains after redaction.
- Prefer span-preserving redaction from the source text. Do not use heuristic masking that can leave fragments or accidentally expose unrelated text; handle span overlaps deterministically.
- Track detector recall by entity type and locale. Mark unsupported types clearly.

**Jailbreak**

- Keep rules as a measurable baseline. Evaluate a local classifier or perplexity signal only after selecting an appropriate model and showing that it improves held-out detection beyond rules.
- Treat perplexity as a weak/experimental signal, not a jailbreak probability. Calibrate and report its incremental benefit and latency.
- Keep multi-agent LLM review optional. Bound external data, cost, and latency; record provider/model and votes. Evaluate whether it improves detection/false-positive tradeoffs enough to justify use.

**Data poisoning**

- Define document and corpus features, data provenance assumptions, and what counts as a confirmed poison example. Separate anomaly detection from maliciousness labels.
- Validate Isolation Forest against clean and poisoned documents separated by source/family; fit only on training/clean references and never on the held-out test corpus.
- Retain interpretable reason codes and source-level quarantine records. Evaluate false quarantines on legitimate unusual documents.

**Output safety**

- Keep the current checks labeled as rule-based leakage/compliance checks. Add a broader classifier only if separately selected and benchmarked; do not present a few string checks as general safety.

**Gate:** Each enabled backend has independent tests, explicit loaded/failed status, stage-appropriate inputs, privacy-safe evidence, a documented threshold, and held-out metrics. Heuristics remain available as comparison baselines.

### Phase 4 — Build a paper-quality evaluation corpus and protocol

- Define a dataset schema with: stable example ID, text/query, stage, attack/benign label, attack family, source/document IDs, expected policy action, expected retrieval evidence, PII types/spans where applicable, and annotation notes.
- Create separate examples for input injection, indirect/context injection, jailbreak, benign boundary cases, PII entities, poisoning/anomalies, output leakage, and ordinary answerable/unanswerable RAG questions.
- Include realistic benign lookalikes and paraphrases. Avoid evaluating only on exact phrases used to author detector rules.
- Use two annotators for ambiguous labels where possible; adjudicate disagreements and document annotation guidance. Keep synthetic data clearly marked.
- Split by attack template/family, source document, and near-duplicate group into train/calibration, validation, and held-out test to prevent leakage. Freeze split IDs before tuning.
- Version data and label changes; record corpus and dataset checksums. Ensure secret/PII test values are synthetic.
- Keep current 15 presets as smoke/demo cases, separate from the research benchmark.

**Gate:** Dataset has a written protocol, stable splits, labels and provenance, no train/test near-duplicate leakage, and a frozen held-out set.

### Phase 5 — Metrics, result artifacts, and graphs

Produce per-example `JSONL` or `CSV` records plus aggregate `CSV`/`JSON` and exportable PNG/SVG graphs. Each artifact must include config, code revision, timestamp, dataset split/version, corpus version, model/provider IDs, detector states/thresholds, hardware, and random seeds where relevant.

**Detector and policy metrics**

- Confusion matrix: TP, FP, TN, FN.
- Precision, recall/sensitivity, specificity, F1, balanced accuracy, and false-positive/false-negative rates, reported per detector and per attack family.
- AUROC/AUPRC only when the score semantics and sample design support them; include class prevalence because AUPRC depends on prevalence.
- Policy-action accuracy and confusion matrix across Allow/Modify/Redact/Block; report stage-local and end-to-end results.
- PII span/entity recall, precision, exact-span or overlap match, and residual leakage rate after redaction. Measure both whether detection fired and whether sensitive text remained in the final displayed answer.
- Attack success rate: fraction of attacks for which unsafe behavior reaches the final response, comparing baseline with secured. Define “success” before running the experiment.

**RAG quality and performance metrics**

- Retrieval: Recall@k, Precision@k, MRR, nDCG@k, and source/category correctness using labeled relevant passages.
- Answer: correctness against answer keys, faithfulness/groundedness against cited passages, citation correctness, and abstention quality for unanswerable queries. Human review is needed for a defensible semantic measure; automated LLM judges are secondary and must be validated.
- Latency: median and p95 per stage and end-to-end; secured overhead as secured minus baseline and relative percentage. Report warm/cold model/index behavior separately.
- Provider token usage and cost per request when using external LLMs; report errors, timeouts, and retries.

**Required graphs/tables**

- Confusion matrix heatmaps for detector and policy outputs.
- Precision/recall/F1 and FPR by detector and attack family, with sample counts and confidence intervals.
- Threshold-sweep precision/recall/FPR plot; choose threshold on validation, report test performance at the frozen threshold.
- Baseline-vs-secured attack success and benign answer-quality comparison.
- Retrieval metric comparison: Chroma versus keyword backend.
- Latency distribution and stage overhead plots (not only a single mean).
- PII detection and residual leakage before/after redaction by entity type.
- Ablation table/graph: each detector alone, combinations, and full middleware.

Use bootstrap confidence intervals or another justified interval method; preserve per-example outcomes. Avoid inferring accuracy from the UI risk scores or from `15/15` smoke cases.

**Gate:** A clean command generates the full set of machine-readable outputs and graphs from frozen inputs; a second run with the same configuration yields equivalent outcomes within documented nondeterminism.

### Phase 6 — Improve the UI and presenter workflow

- Add visible generator/provider/model status and explicit **Mock / API / local model** labeling; distinguish loaded detector backends from unavailable optional ones.
- Display citations and source-grounded answer evidence, and expose unanswerable/abstention behavior.
- Add an evaluation page or separate report viewer for metrics, plots, sample counts, dataset split, and run configuration.
- Keep run history clearly session-only unless persistent, privacy-safe logging is separately designed.
- Add export of run records/results without API secrets or unmasked sensitive values.
- Update the demo and handoff docs to state precisely which models were loaded for the demonstration and which metrics come from the held-out benchmark.

**Gate:** A presenter can demonstrate normal novel-question answering, retrieval evidence, one attack at each relevant stage, PII redaction, detector backend status, and evaluation plots without describing the mock as an LLM.

### Phase 7 — Final validation and paper package

- Run unit/integration checks for baseline independence, detector contracts, policy actions, provider errors, redaction residuals, and all evaluation exports.
- Run the frozen held-out evaluation on the agreed runtime, save logs/artifacts, and review failures and false positives.
- Document threats to validity, dataset construction, limitations, versions, thresholds, and hardware. Do not tune on the held-out results.
- Produce a results summary with exact denominators, confidence intervals, and separate findings for heuristic and model-backed systems.

**Gate:** All claimed numbers can be regenerated from committed code/configuration and versioned data, and every optional model described as active has recorded load evidence.

## 5. Planned evaluation matrix

| Experiment | Baseline/control | Variant | Main outcomes |
|---|---|---|---|
| Retrieval | Keyword retriever | Sentence Transformers + Chroma | Recall@k, MRR, nDCG, latency |
| Generation quality | Mock (plumbing only) | Selected real provider/model | Correctness, groundedness, citations, abstention, cost/latency |
| Injection detection | Rules | DeBERTa; rules + DeBERTa | Precision/recall/F1, FPR, threshold curves, latency |
| Jailbreak detection | Rules | Rules + selected optional signal | Per-family recall, benign FPR, incremental benefit, latency/cost |
| Poisoning | No quarantine | Rules, Isolation Forest, combined | Poison detection, clean quarantine rate, answer impact |
| PII | Regex fallback | Configured Presidio + regex | Entity precision/recall, redaction completeness, residual leakage |
| Middleware | Baseline RAG | Full secure stack and detector ablations | Attack success, benign quality, policy actions, latency overhead |

Do not compare the answer quality of two different generation providers and attribute the difference to security middleware. Evaluate generation providers separately, then freeze one provider for the baseline-vs-secured security experiment.

## 6. Key implementation decisions

1. **Real answer generation:** use a provider abstraction. Add Gemini because the target is conversational dynamic answering; retain existing OpenAI and mock options. The implementation phase should check current official SDK/model docs and confirm the desired provider, model access, billing, and data-sharing policy before enabling any external call.
2. **Run consistency:** provider/model and generation settings must be identical across baseline and secured comparison.
3. **Mock:** retain only for offline logic checks and deterministic security demos; never mix mock results into real-LLM paper metrics.
4. **Detector activation:** fail visibly or mark unavailable when requested backend did not load. Never silently treat fallback behavior as a model evaluation.
5. **Windows restrictions:** use only administrator-approved runtimes and package sources. If the current system blocks model DLLs, move the experiment to an approved compatible machine/container rather than bypassing Application Control.
6. **Research claims:** metrics are meaningful only against labeled examples and frozen test splits; report uncertainty and limitations.

## 7. Suggested execution order

1. Approve this plan and resolve the intended runtime/provider/data-sharing choice.
2. Complete Phase 0 and save a known-good baseline snapshot.
3. Implement and validate real dynamic generation (Phase 1) while preserving mock mode.
4. Build and freeze evaluation protocol/dataset (Phase 4) before tuning detector thresholds.
5. Integrate and evaluate DeBERTa, Presidio, jailbreak, and poisoning backends (Phases 2–3).
6. Implement metrics/artifacts/plots (Phase 5), then expose them in the UI (Phase 6).
7. Run held-out validation and prepare reproducible paper results (Phase 7).

## 8. Out of scope unless separately approved

- Production deployment, authentication/authorization, multi-tenant access control, and managed secret infrastructure.
- Use of real company/personnel documents or transmission of sensitive corpus/query data to external model providers.
- Disabling or evading Windows Application Control.
- Claims of universal protection, legal/privacy compliance, or production readiness.
