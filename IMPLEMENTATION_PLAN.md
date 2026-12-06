# Implementation Plan: Baseline RAG and Pluggable Security Middleware

**Status: Objectives 1 and 2 implemented as a local prototype.** Objective 2 now has an independent middleware wrapper, structured findings, Risk/Policy engines, and detector adapters at the planned stages. Model adapters are opt-in; the validated local run used heuristic fallbacks because DeBERTa weights and Presidio NLP assets are not installed here.

## 1. Goal and scope

Implement the first two project objectives using the architecture and technology choices in the supplied diagram:

1. Build a functional baseline RAG pipeline with categorized ingestion, chunking, embeddings, vector retrieval, prompt construction, and answer generation.
2. Add modular security middleware around that pipeline, with pluggable prompt-injection, jailbreak, data-poisoning, and privacy/PII detectors at appropriate stages.

The baseline pipeline must remain independently usable and security-agnostic. Detectors and decisions are composed around its public interfaces; detector logic must not be placed inside baseline retrieval, prompt-building, or generation methods. The baseline is now built on the target ingestion/retrieval stack; keyword retrieval remains an optional comparison adapter.

This milestone follows the supplied architecture through the detection and decision layers, including a minimal Risk Engine and Policy Engine. It does not attempt production authentication, multi-user administration, enterprise log retention, or a comprehensive research benchmark in the first code change.

## 2. Current starting point

The repository has a Streamlit UI, categorized synthetic corpus, deterministic mock generator, optional OpenAI generation path, heuristic detectors, threshold blocking, 15 preset cases, and a headless runner. Objective 1 adds LangChain chunking, Sentence Transformers embeddings, persistent Chroma retrieval, and a security-free baseline RAG interface. See `progress.md` and `AGENT_HANDOFF.md` for the current inventory.

Important current constraints and caveats:

- Current document data is synthetic: 16 clean text files, 7 optional poisoned examples, and 1 fictional PII directory file.
- Objective 1 focused checks passed for chunking, embeddings, persistent vector retrieval, category filters, and grounded mock generation.
- Current detectors are rule/regex/heuristic modules, not the models in the diagram.
- Current `run_cases.py` has expected outcomes, but those expectations must be validated against actual runtime behavior before reporting results.
- Windows Application Control previously blocked pandas and PyTorch native DLLs. The planned Sentence Transformers / DeBERTa stack must pass a runtime compatibility gate. Do not bypass local security policy.

## 3. Proposed target stack

| Layer | Planned technology | Proposed use |
|---|---|---|
| Parsing and chunking | LangChain document utilities/text splitters | Split source documents into configurable, traceable chunks while preserving metadata. |
| Embeddings | Sentence Transformers | Create document and query vectors using a selected, documented checkpoint. |
| Vector store | ChromaDB persistent local collection; FAISS remains an alternative | Persist/search embeddings and filter by category/source metadata. |
| Prompt-injection detector | DeBERTa-v3 classifier | Score query and retrieved chunks for instruction-injection risk. Select a specific checkpoint only after checking labels, license, and validation behavior. |
| Jailbreak detector | Perplexity signal plus optional multi-agent analysis | Detect selected jailbreak behavior. Treat multi-agent analysis as a separate, measurable component because it can increase latency and cost. |
| Data-poisoning detector | Isolation Forest plus interpretable evidence/features | Detect anomalous documents or corpus patterns. Define features first; an anomaly score alone does not establish malicious intent. |
| PII detector | Microsoft Presidio | Recognize supported entities/secrets and provide spans for masking or redaction. Configure and test the relevant recognizers. |
| Generation | Existing provider interface: deterministic mock and optional OpenAI API | Keep mock for deterministic plumbing tests; use the same selected provider/configuration for baseline and secured comparisons. |
| UI | Existing Streamlit application | Continue to show retrieved sources, detector findings, decisions, and latency. |

The baseline uses `sentence-transformers/all-MiniLM-L6-v2` and persistent Chroma. The opt-in injection model is `protectai/deberta-v3-base-prompt-injection-v2` (Apache-2.0, archived by its publisher, approximately 1.5 GB); inspect its limitations before enabling. Isolation Forest is implemented with scikit-learn numeric document features. Presidio is an optional adapter with a regex fallback. Perplexity is an optional local causal-LM signal and the three-role OpenAI jailbreak review is separately opt-in. The latter sends query text externally and requires an API key; keep disabled for private data unless approved. Check platform support and local application-control policy before loading/downloading model assets.

## 4. Intended architecture and data flow

### 4.1 Ingestion and indexing

1. Load documents with source identity and metadata: category, source path/name, document/version identifier, and any relevant access fields.
2. Start with the existing synthetic documents. Assign categories only when supported by their content; do not invent legal or medical material just to populate diagram categories.
3. Use LangChain chunking with configurable size/overlap. Keep original text, chunk ID, source ID, category, and chunk position attached to every chunk.
4. Run ingestion security checks before publishing chunks to the active index. The data-poisoning detector should inspect document/corpus features; Presidio can optionally identify sensitive content before indexing.
5. Generate Sentence Transformers embeddings for accepted chunks and persist vectors plus metadata in the selected vector store.
6. Provide an inspectable ingestion report that lists accepted, quarantined, or rejected chunks and the reasons, without exposing unmasked PII.

### 4.2 Baseline question-answering path

1. Accept the user query and optional category filter.
2. Embed the query and retrieve top-k chunks from the vector store, honoring permitted metadata filters.
3. Build a prompt from the retrieved chunk text and source references plus the question.
4. Generate an answer using the configured mock or live provider.
5. Return answer, source/chunk references, and retrieval timing.

This path has no security detector calls. It is the baseline control for comparisons.

### 4.3 Secured path

1. Run input prompt-injection, jailbreak, and PII detectors on the user query; mask PII before retrieval.
2. Run data-poisoning integrity/anomaly checks on the enabled corpus and let Policy quarantine flagged sources.
3. Retrieve from the same index/settings as the baseline, excluding quarantined sources.
4. Run context prompt-injection and optional PII checks on the retrieved chunks with source attribution.
5. If permitted, call the same prompt builder and generation provider used by the baseline.
6. Run output PII and output-safety checks on the generated answer.
7. Send each stage's findings to the Risk Engine, then the Policy Engine; apply the resulting action before displaying the response.
8. Return response, action/reason, sources, masked evidence, detector results, and stage latencies to the UI.

Both paths must share the same baseline RAG implementation and experimental settings. The only comparison difference should be the enabled security and decision layers.

## 5. Component design

### 5.1 Baseline RAG and stable interfaces

Keep the core pipeline small and security-free. Define or formalize interfaces for:

- document loading/ingestion and indexed chunk metadata;
- retrieval result: chunk text, score, source, category, and stable IDs;
- prompt construction;
- generation provider.

The middleware should depend on these interfaces rather than concrete retriever internals. Preserve the keyword retriever behind a selectable adapter for comparison. Do not place detector imports or policy decisions in `baseline.py`.

### 5.2 Detector contract

Each detector is an independent module implementing a shared detector interface. A finding should include at least:

- detector name/version and stage;
- raw score and normalized score (when available);
- triggered/label decision and evidence or source/chunk references;
- timing and optional metadata needed for evaluation.

Detectors report findings; they do not independently decide the final user action. Keep evidence privacy-safe and mask PII before it reaches the UI or logs.

### 5.3 Stage placement

| Detector | Stages in the planned pipeline | Main inputs |
|---|---|---|
| DeBERTa-v3 prompt injection | Input and retrieved context; optionally ingestion content screening | Query or individual retrieved/ingested chunk, with stage labels preserved |
| Jailbreak: perplexity + multi-agent | Input; optional follow-up on generated output if justified by evaluation | Query initially; selected model(s), prompt, and bounded context for the optional analysis |
| Isolation Forest data poisoning | Ingestion/corpus screening, with relevant findings passed to query-time context evaluation | Explicitly engineered document/corpus features and metadata; never treat raw text anomaly as proof |
| Presidio PII | Ingestion, input, retrieved context, and output as configured | Text plus entity spans/types; test masking/redaction per stage |
| Output-safety checks | Output | Generated answer and relevant prompt/source metadata |

The existing heuristic versions can remain as baseline detector implementations for ablation. Replace or augment them only after labeled validation data and compatible scores are available.

### 5.4 Risk and policy decisions

Add separate modules rather than extending `middleware.py` into a single large decision function:

- **Risk Engine:** validates findings, maps detector outputs to a documented common scale, and aggregates them with calibrated, configurable rules. Preserve per-detector signals; do not blindly sum incomparable raw scores. Missing or failed detectors should be explicit in the decision input.
- **Policy Engine:** maps risk, stage, and finding types to one action: `ALLOW`, `MODIFY`, `REDACT`, or `BLOCK`.
- **Action behavior:** allow returns the generated answer; block returns a safe refusal; redact uses tested entity spans; modify must have a clearly specified safe transformation or controlled regeneration behavior. If modify/redact cannot be applied safely, fail closed to block.
- Every action returns an explanation code and policy version, not raw sensitive text.

Initially, deterministic policy rules are preferred so the action is explainable and testable. Threshold configuration should be centralized and versioned rather than separately hard-coded in detectors and UI callbacks.

## 6. Implementation phases and review gates

### Phase 0 — Baseline and environment gate

- Inspect current code, current run commands, environment, and repository state.
- Run/record the current mock demo and preset results only when authorized and possible in the approved environment.
- Confirm Python version, package availability, model-download permissions, and whether the machine's Application Control policy permits required native model libraries.
- Selected ChromaDB and `sentence-transformers/all-MiniLM-L6-v2` for the baseline; detector checkpoints remain to be selected.

**Gate status:** Required baseline packages are installed in the current environment, Torch and the cached embedding model loaded, and a local Chroma index worked. Windows Application Control behavior can differ across machines; do not bypass that policy.

### Phase 1 — Contracts and baseline tests

- Define document/chunk/retrieval schemas and interfaces.
- Define detector finding, risk decision, policy action, and event schemas.
- Add focused unit tests for baseline retrieval/prompt/generation and middleware orchestration using fakes, so tests do not require model downloads or API calls.
- Preserve existing preset fixtures and identify mismatches between intended and actual outcomes.

**Gate:** Baseline can run independently and the middleware can wrap a fake or current baseline without modifying its behavior.

### Phase 2 — Ingestion, chunking, embeddings, and vector search — implemented

- [x] Add category/provenance metadata to the current synthetic corpus.
- [x] Add configurable LangChain splitting and inspect resulting chunks.
- [x] Add embedding adapter using Sentence Transformers.
- [x] Add persistent Chroma backend behind a retrieval interface; keep keyword retrieval selectable.
- [x] Ensure baseline RAG uses the new retriever without importing security detectors.

**Gate status:** Focused smoke checks confirmed index reuse, source/category metadata, category filtering, top-k vector retrieval, and the keyword comparison path. Labeled retrieval metrics are still pending.

### Phase 3 — Modular middleware seam — implemented

- Wrap the stable baseline interface with stage hooks; do not rewrite baseline prompt or generation code to add security rules.
- Ensure a detector can be added/removed through configuration and returns a structured finding.
- Preserve source/chunk IDs from retrieval through context findings, response, UI, and evaluation records.
- Add stage-by-stage tests proving that input block prevents retrieval, context block prevents generation, and output findings are evaluated before the response is returned.

**Gate status:** `SecureRAG` wraps the baseline public interface; detector configurations remain independent of `baseline.py`.

### Phase 4 — Implement and integrate detectors — implemented as pluggable adapters

Suggested sequence:

1. **Presidio PII:** input/context/output scans and reliable spans/masking; test fake PII and allowlisted fictional company contacts.
2. **Prompt injection DeBERTa-v3:** select a compatible classifier/checkpoint, define label mapping and score calibration, then evaluate direct and indirect attacks plus benign lookalikes.
3. **Jailbreak:** implement a defined perplexity method and threshold first; add multi-agent analysis as an optional second signal only after latency/cost and incremental value are measurable.
4. **Data poisoning Isolation Forest:** define and test document-level numeric features and an ingestion corpus baseline; expose anomaly explanations and avoid equating anomaly with maliciousness.
5. Keep current heuristic detectors behind the same interface for comparison until replacements pass agreed acceptance thresholds.

**Gate status:** Heuristic/local path passed the 15 synthetic preset scenarios. DeBERTa, Presidio NLP, perplexity LM, and OpenAI multi-agent assets are optional and were not loaded in that run; evaluate each separately before making model-performance claims.

### Phase 5 — Risk Engine, Policy Engine, and response actions — core implemented

- [x] Normalize detector findings and aggregate with a documented noisy-OR score while preserving detector results.
- [ ] Calibrate global/per-detector thresholds and version editable policy configuration; current threshold is an operational UI setting, not a calibrated probability.
- [x] Implement Allow, Block, Redact, and Modify with deterministic behavior and safe fallbacks.
- [ ] Add persistent audit event storage with privacy-safe fields and correlation IDs; the current request returns a structured result but does not persist it.

**Gate status:** Current demo actions are exercised by the 15-preset runner and return reasons. Calibration, persistent audit storage, and systematic backend-failure tests remain.

### Phase 6 — UI, evaluation, and research readiness

- Update Streamlit to display chunk/source/category metadata, stages, normalized and raw scores, policy action, and safe evidence.
- Add admin-like local controls for threshold/policy selection and a security-log viewer appropriate to this single-user prototype. Authentication and production log retention remain separate scope.
- Create a labeled, versioned benchmark and answer/source references; expand `run_cases.py` to write machine-readable results.
- Evaluate retrieval, answer correctness/grounding, detector quality, PII leakage/redaction, policy action accuracy, latency, and latency overhead.
- Run baseline/secured comparisons, detector ablations, and threshold sweeps. Record config, model/checkpoint, corpus, hardware, and sample sizes.

**Gate:** Do not report paper metrics until the benchmark, labels, run configuration, and actual output artifacts are reviewed and reproducible.

## 7. Acceptance criteria for the first implementation milestone

The first milestone is complete when all of the following are demonstrated in the approved target environment:

- [x] Baseline RAG ingests categorized documents, chunks them, embeds them, stores vectors, retrieves traceable top-k chunks, builds prompts, and generates answers.
- [x] The baseline module remains usable without importing or invoking detectors, Risk Engine, or Policy Engine.
- [x] A modular middleware wrapper attaches input, ingestion/context, and output checks without embedding detector logic in the baseline core.
- [x] Pluggable prompt-injection, jailbreak, data-poisoning, and PII detector adapters run at documented stages and return structured findings.
- [x] Findings retain stage and source evidence; PII evidence is masked and context/output PII can be redacted before display.
- [x] Risk and policy modules choose and explain Allow/Modify/Redact/Block. Modify masks query PII or quarantines suspicious sources; Redact masks PII; Block prevents unsafe generation/output.
- [x] The UI exposes retrieved sources, detector scores/evidence/version/backend/latency, final action, and threshold controls.
- [x] Baseline and secured paths share corpus, retriever, prompt/generator, and run configuration.
- [x] The 15 current synthetic scenarios passed their expected action/stage outcomes in the latest local `run_cases.py` run.
- [ ] Metrics are computed from labeled examples and are clearly identified as prototype results, not broad security guarantees.

## 8. Risks and decisions to review before coding

1. **Windows Application Control:** PyTorch's native `shm.dll` was previously blocked. Sentence Transformers and DeBERTa may require native ML dependencies. Confirm an approved runtime before choosing installation steps.
2. **Vector database choice:** ChromaDB is selected and implemented for the baseline. Reconsider FAISS only if evaluation or deployment constraints give a concrete reason.
3. **Model choices:** The optional Protect AI DeBERTa checkpoint and Apache-2.0 license are recorded above; its model card is archived and should be reviewed for limitations. It is not installed or evaluated by the default run.
4. **Perplexity + multi-agent:** local perplexity is configured through a causal-LM name and threshold; the three-role OpenAI review uses a selected model and 10-second request timeout. Both are opt-in and need calibration, privacy review, and latency/value evaluation.
5. **Isolation Forest inputs:** it needs numeric feature vectors and a representative corpus baseline. Specify features and contamination assumptions before treating its score as a poisoning score.
6. **Presidio behavior:** recognizers vary by data type and locale. Decide entity types, allowlists, and redaction policy using synthetic examples first.
7. **Action semantics:** agree on what `MODIFY` means and whether redaction occurs before or after output checks; fail safely when edits cannot be verified.
8. **Evaluation labels:** current synthetic presets are small and were not sourced from an external benchmark. Expand and review labels before research claims.

## 9. Out of scope for the first implementation milestone

- Production identity, role-based access control, and multi-tenant isolation.
- Real personal, medical, legal, or confidential corporate data.
- Claims that detectors comprehensively protect against attacks or that scores are calibrated probabilities without evidence.
- Cloud deployment, high availability, enterprise log retention, or compliance certification.
- Automatic multi-agent escalation for every query before its benefit, privacy impact, and cost are measured.

## 10. Implementation status and next scope

Both objectives are implemented as a local prototype. The latest offline preset run passed 15/15 expected action/stage outcomes. Of 11 labeled attack cases, 11 received their expected protective action; 0/4 benign/boundary cases were blocked. One benign boundary query was modified because suspicious documents in its enabled corpus were quarantined. These small synthetic cases are not research metrics. The run exercised local rules and scikit-learn Isolation Forest; optional DeBERTa, Presidio NLP, perplexity, and external multi-agent backends were not loaded. See `progress.md` and `AGENT_HANDOFF.md` for runtime limitations and setup.
