# Project Progress: Modular Security Middleware for RAG

**Status (updated 2026-11-17):** The baseline RAG, modular middleware, and six policy actions are implemented. Chroma and Keyword each completed the 25-question held-out mock QA evaluation and the 18-case preset action suite. Groq (`openai/gpt-oss-20b`) and mock each completed a Chroma + DeBERTa secured help-desk query. DeBERTa loaded in both; Presidio failed to initialize because Windows Application Control blocked a native DLL, so PII uses regex fallback. Groq and Chroma work together for the tested queries; Gemini and OpenAI still need fresh live validation. The deterministic Python mock is not an LLM. These component and dataset checks are documented in [END_TO_END_VALIDATION.md](END_TO_END_VALIDATION.md); they are not a research benchmark.

## Overall progress

The end-to-end demo prototype now includes categorized local retrieval, a separate baseline, modular security hooks, detector findings, risk aggregation, all six policy actions, and 18 preset scenarios. This is an informal feature-completion estimate, not a test score or research result. Remaining work is model-backend validation, deployment hardening, and research evaluation.

The project is **not close to production readiness** in the sense of providing a deployable, validated security product. Production readiness would require a defined set of requirements and much more security, privacy, evaluation, and operational work.

## What is implemented

| Area | Current implementation | Main files |
|---|---|---|
| Demo interface | Streamlit page compares baseline and secured answers, shows retrieved chunks, detector evidence, latency, a session-only history, corpus audit, detector coverage, and a retrieval-backend selector. | `app.py` |
| Knowledge base | Fictional Acme Corp handbook as text files: currently 16 clean documents. There are also 7 optional suspicious/poisoned documents and 1 synthetic employee directory file. | `data/docs/`, `data/poisoned/`, `data/pii/` |
| Ingestion | `data/document_metadata.json` assigns category/kind metadata; LangChain's recursive splitter creates source-traceable chunks with stable IDs and offsets. | `data/document_metadata.json`, `ingestion.py` |
| Retrieval | Sentence Transformers `all-MiniLM-L6-v2` embeddings are stored in persistent Chroma collections. Category filters and cosine-ranked top-k retrieval are supported. The keyword fallback now ranks related sources together to include multiple matching passages from one handbook document. | `retrieval.py`, `data/vector_store/` (generated, gitignored) |
| Baseline RAG | Loads categorized files, chunks/indexes them, retrieves passages, builds a source-attributed prompt, and generates an answer without middleware checks. It exposes a full `query()` method plus separate pipeline methods. | `baseline.py`, `ingestion.py`, `retrieval.py`, `llm.py` |
| Mock generation | Deterministic Python rules produce selected vulnerable demo responses; other questions use term overlap to select relevant sentences from retrieved text. It is a mock generator, not a local LLM. | `llm.py` |
| Generation providers | Deterministic Python mock plus Gemini, Groq, and OpenAI APIs share a provider interface. A live Groq answer was verified against retrieved help-desk passages on 2026-11-17. API modes require credentials/network/model access; mock is not a local LLM. Provider, model, template version, generation parameters, token usage, and latency are returned without secrets. | `llm.py`, `baseline.py`, `middleware.py`, `app.py` |
| Middleware | Runs input, ingestion, context, and output hooks around the unchanged baseline; records per-stage latency and retains source metadata. | `middleware.py` |
| Prompt-injection detector | Rule fallback checks input/context. Protect AI DeBERTa-v3 v2 is revision-pinned, validates the checkpoint's SAFE/UNSAFE labels, records separate model/rule scores and backend state, and is exposed through Rules only / DeBERTa only / combined UI modes. Held-out smoke evaluation completed; see metrics and sample-size limits in `EVALUATION_RESULTS.md`. | `detectors/prompt_injection.py`, `app.py` |
| Jailbreak detector | Rule, pinned classifier-only, and combined modes are available; local causal-LM perplexity and three-role OpenAI assessment remain separately opt-in. | `detectors/jailbreak.py`, `app.py` |
| Output-safety detector | Checks generated text for selected prompt-leakage or jailbreak-compliance signals. | `detectors/output_checks.py` |
| Data-poisoning detector | Ingestion-time integrity rules plus scikit-learn Isolation Forest on numeric document features; policy quarantines flagged sources before retrieval. | `detectors/data_poisoning.py` |
| PII detector | Input/context/output scanner uses Presidio when configured and installed, otherwise the regex fallback. Input is masked; context/output PII can be redacted. | `detectors/pii.py`, `policy_engine.py` |
| Decision layer | Risk Engine combines normalized scores for reporting; Policy Engine selects Allow, Modify, Redact, Retrieve Again, Regenerate, or Block with a reason and version. | `risk_engine.py`, `policy_engine.py` |
| Preset scenarios | 18 cases cover grounded benign questions, prompt injection, jailbreak, output repair, PII, and data poisoning. The app suggests case-specific settings. | `cases.py`, `app.py` |
| Evaluation runner | `run_cases.py --output-dir data` saves synthetic preset outcomes as aggregate JSON, per-case CSV, and baseline-versus-secured latency SVG; records forced mock/keyword/regex configuration. `run_evaluation.py --retrieval-backend both` compares keyword and Chroma on the same labeled QA examples. | `run_cases.py`, `run_evaluation.py`, `data/preset_eval_20261115T193532Z_metrics.json` |
| Labeled evaluation | Version 1.4.0 has 156 authored synthetic examples, 100 public benign JailbreakBench records, 48 source-grouped RAG QA examples, three fresh detector ablations, and a 25-question paired retrieval/mock-answer evaluation. | `build_eval_dataset.py`, `run_evaluation.py`, `data/evaluation_dataset_v1_4_0.jsonl`, `EVALUATION_RESULTS.md` |
| Project documentation | Setup, presenter flow, query explanations, and current architecture/limitations are documented. | `README.md`, `demo.md`, `queries.md` |

## How the request flow works

1. The user chooses a preset or enters a custom question and selects detector/corpus options.
2. Ingestion reads the manifest, validates categories and source files, chunks documents, embeds chunks, and indexes them in Chroma. Optional poisoned and PII files are included only when enabled.
3. Vector retrieval embeds the query and returns top matching passages with source, category, title, chunk ID, and cosine score. The keyword adapter remains available for comparison.
4. The baseline path combines passages and the question into a prompt and generates an answer directly.
5. The secured path masks input PII, scans the corpus for poisoning and quarantines flagged sources, scans retrieved context, builds the same prompt, generates, and checks output.
6. The Risk Engine summarizes signals. The Policy Engine applies Allow, Modify, Redact, Retrieve Again, Regenerate, or Block before display.
7. The Streamlit UI displays both paths and the action, evidence, scores, and latency.

Mock mode is deterministic Python logic. The UI offers Groq, Gemini, and OpenAI API generation; baseline and secured answers use the same selected provider, model, prompt template, and generation parameters. A live Groq answer was checked on 2026-11-17. A live API comparison makes two provider calls when both paths generate. Keyword is the configured safe default. Chroma and the cached Sentence Transformers model completed a small v1.4.0 offline evaluation; the reported cold start and warm timings are not stable latency claims. Rule detectors remain as fallbacks; model-backed adapters are opt-in and need separate validation.

## What remains

### Immediate: verify the current implementation

- [x] Confirm Torch imports, install the baseline dependencies, load the cached Sentence Transformers model, and import the Streamlit module in this environment.
- [x] Verify Chroma retrieval and mock answers on 25 held-out QA examples; human semantic answer quality remains unverified.
- [ ] Run the app interactively in the user's target Windows setup; local checks do not certify every managed endpoint configuration.
- [x] Reconstruct middleware and policy flow; the latest offline run matched 18/18 preset action/stage expectations. Of 12 labeled attack cases, 12 received the expected protective action; 0/6 benign/boundary cases were blocked. One boundary case was modified because suspicious documents in its enabled corpus were quarantined.
- [ ] Check retrieval for the context-dependent cases (indirect injection, conflicting leave fact, expense redirect, near-duplicate documents, and the mild boundary notice).
- [x] Run `python run_cases.py` against the keyword baseline and inspect expected versus actual actions/stages. This is a smoke run, not a benchmark.
- [x] Compare keyword and Chroma retrieval on the same 25 held-out mock QA examples; see linked metrics and per-query latency chart in `EVALUATION_RESULTS.md`.
- [ ] If using the OpenAI path, verify it separately with a valid API key and model access. Do not include a key in source control or the report.

### Research evaluation

- [x] Create a fixed, source-grouped v1.4.0 dataset with separately labeled benign, attack, PII, output-safety, poisoning, and expanded RAG-QA cases; document provenance and split sizes.
- [x] Add a runner for retrieval ranking, detector confusion metrics, PII exact-span metrics, grouped bootstrap intervals, and latency summaries.
- [ ] Add larger, independently reviewed and properly licensed external benchmark data; current results are smoke checks only.
- [x] Run rules-only, DeBERTa/classifier-only, and combined detector ablations on the held-out v1.4.0 set. Threshold tuning/selection on validation remains to be done.
- [ ] Measure answer correctness and grounding against reference answers/source passages; separately measure attack compliance and PII leakage.
- [ ] Compare baseline and secured paths under the same queries and corpus. Repeat where live model nondeterminism affects results.
- [ ] Report baseline-versus-secured latency with repeated cold/warm measurements; current runner measures per-detector and retrieval latency only.
- [ ] Treat current heuristic scores as scores, not calibrated probabilities. Calibrate them before interpreting them as risk probabilities.

### Further engineering

- [ ] Tune chunk size/overlap and compare vector retrieval with the retained keyword backend on labeled queries. Chunking and metadata exist, but retrieval quality is not benchmarked yet.
- [x] Add policy actions for allowing safe requests, modifying input/quarantining suspect sources, redacting PII, retrying retrieval without a flagged source, regenerating unsafe output once, and blocking unsafe requests or failed retries.
- [ ] Expand detector coverage and test evasion, benign lookalikes, multiple languages, and realistic document formats.
- [ ] Add persistent, access-controlled audit records and appropriate privacy/data-retention controls if the application needs operational history.
- [ ] Define deployment requirements such as authentication, secrets management, monitoring, error handling, and security review before production use.

## Important limits to state in a presentation

- The Acme policy corpus and employee directory are fictional and prepared for this demonstration; they are not an external benchmark or real company policy source.
- Default retrieval uses embeddings and returns passages, but cosine similarity is not answer correctness or a calibrated risk probability. The keyword backend remains available for comparison.
- The mock generator is not an AI model and does not represent real model behavior. For ordinary queries it selects matching sentences from retrieved passages; selected attack presets trigger scripted replies so the middleware can be demonstrated offline. The headless case runner explicitly selects the mock even if an API key exists in `.env`.
- Rules remain as fallbacks; Isolation Forest is a fitted unsupervised anomaly model. Optional DeBERTa/Presidio/perplexity/OpenAI-agent backends are not enabled in the validated default run. These components can miss attacks and flag benign content.
- Preset expected results are demonstration targets. Verify that relevant files were retrieved and record actual runtime outcomes before claiming a detector succeeded.
- The latest smoke run matched 18 of 18 authored preset action/stage expectations. This tiny, synthetic set is not a research benchmark and does not establish general detector accuracy.
- The project is a research/demo prototype and does not establish production security.

## Short progress statement for a presentation

> The project now has a separate baseline RAG pipeline and a pluggable security wrapper. Injection, jailbreak, poisoning, and PII checks run around ingestion, retrieval, and output, with Risk and Policy engines selecting Allow, Modify, Redact, Retrieve Again, Regenerate, or Block. All 18 authored synthetic scenarios matched their current expected actions in one offline run. The optional model-backed detector integrations still need separate validation, and these results are not a research benchmark or a production security guarantee.
