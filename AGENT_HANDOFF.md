# Project Handoff and Target Architecture

This document is the long-lived handoff for future contributors and Codex agents working on this repository. Read it together with `progress.md` for current status, `README.md` for setup, `demo.md` for the presenter walkthrough, `queries.md` for the preset query guide, and `END_TO_END_VALIDATION.md` for the latest backend checks, metrics, artifacts, and known runtime limitations.

## 1. Project goal

Build and evaluate a modular security middleware architecture for Retrieval-Augmented Generation (RAG). The project should demonstrate how risks can be detected at ingestion, retrieval/context, and generation/output stages, and how detector findings can drive clear policy actions.

The research/demo objectives discussed so far are:

- Compare an unprotected baseline RAG pipeline with a secured pipeline using the same questions, documents, and model configuration.
- Show what knowledge is indexed, what is retrieved, and how retrieved content affects the answer.
- Demonstrate direct prompt injection, jailbreak attempts, document-borne attacks/data poisoning, and PII exposure using controlled examples.
- Make detector decisions observable: stage, score, evidence, threshold, final action, and latency.
- Evaluate correctness and security with repeatable cases and report metrics such as accuracy, precision, recall, F1, attack detection rate, false-positive rate, answer correctness/grounding, retrieval quality, and latency overhead.
- Keep statements about results tied to actual runs. Do not present intended preset outcomes as measured results.

## 2. Current project: preserve this as the starting point

The repository contains the working prototype for Objectives 1 and 2 plus a first synthetic evaluation harness. It is not production ready or paper validated. Preserve the distinction between wired code, runtime-verified components, and unavailable external/model services:

- Streamlit comparison UI in `app.py` with baseline and secured result columns, detector controls, corpus toggles, corpus audit, detector coverage, and per-session run history.
- A fictional text corpus: 16 clean Acme Corp documents in `data/docs/`, 7 optional suspicious/poisoned documents in `data/poisoned/`, and one synthetic employee-directory document in `data/pii/`.
- Categorized ingestion in `data/document_metadata.json`, LangChain recursive chunking in `ingestion.py`, Sentence Transformers embeddings, and persistent Chroma vector retrieval in `retrieval.py`. The keyword retriever remains selectable for comparison. Retrieval results include source/category/title/chunk metadata.
- Deterministic Python mock generation plus Groq, Gemini, and OpenAI API adapters in `llm.py`. Mock is not an LLM. Groq uses the OpenAI-compatible endpoint and the existing OpenAI client; a live `openai/gpt-oss-20b` answer was verified against retrieved help-desk passages on 2026-11-17. Gemini previously returned 504/503; verify again before relying on it. Gemini 3 models use low thinking level by default in this project.
- A shared structured detector contract in `detectors/base.py`, including version, latency, evidence, and metadata. Prompt injection has an optional DeBERTa-v3 adapter with rule fallback; jailbreak has rule, optional local perplexity, and opt-in three-role OpenAI review; data poisoning uses integrity rules plus scikit-learn Isolation Forest; PII uses Presidio when installed/configured and regex fallback otherwise.
- A security middleware wrapper in `middleware.py`, separate `risk_engine.py` and `policy_engine.py`, and six actions: `ALLOW`, `MODIFY`, `REDACT`, `RETRIEVE_AGAIN` (exclude the flagged context source and retry once), `REGENERATE` (retry unsafe output once with stricter grounding instructions), and `BLOCK` (including failed retries).
- Eighteen preset scenarios in `cases.py` and a headless runner in `run_cases.py`; `--output-dir` writes aggregate JSON, per-case CSV, and a baseline-versus-secured latency SVG in forced mock/keyword/regex mode. Latest console run matched 18/18 expected actions/stages, 12/12 expected protective actions for attack cases, and blocked 0/6 benign/boundary cases. One boundary case was modified because poisoned documents were enabled.
- Evaluation dataset v1.4.0 (156 authored synthetic rows plus 100 benign JBB-Behaviors rows under MIT license), with 48 source-grouped RAG QA questions. `run_evaluation.py` emits per-example JSONL, metric JSON/CSV, and ranking, answer, detector, and per-query latency SVGs. Fresh rules-only, classifier-only, and combined detector ablations are linked from `EVALUATION_RESULTS.md`.

The data is synthetic and was prepared for this demonstration, not collected from a real company or public benchmark. Keep this provenance clear in demos and research writing.

### Current validation status

On 2026-11-17, live Groq generation returned an answer grounded in `docs/help_desk.txt` and `docs/incident_reporting.txt`; the response included ticket fields and warned not to send passwords or authentication codes. Streamlit AppTest loaded with no exceptions. The context retry check removed `poisoned/poisoned_doc.txt` and answered from clean password-policy passages. A local preset smoke run matched all 18 expected actions/stages. These checks are implementation verification, not independent research results.

Latest detector evaluation uses 161 held-out rows in v1.4.0, including 8 authored jailbreak examples and 100 external benign examples. Jailbreak F1 on the authored examples was 0.857 rules-only, 0.400 classifier-only, and 0.857 combined; public benign false-positive rates were 0.00, 0.02, and 0.02. Prompt-injection F1 was 0.40 rules-only and 1.00 DeBERTa-only/combined on eight authored examples. These tiny samples do not establish broad detector performance; the public subset has no attack positives. The 25-row held-out RAG QA set and all run artifacts are detailed in `EVALUATION_RESULTS.md`. Presidio was unavailable because Windows Application Control blocks a spaCy DLL, so regex PII fallback was used. Groq connectivity was live-verified with one answer; no live-generated answer metrics have been collected. The deterministic mock is synthetic Python, not an LLM or general answer engine.

Earlier sessions reported Windows Application Control errors for pandas and PyTorch. The current execution environment imported Torch successfully, but future environments must recheck native-library and model-download access. Do not attempt to bypass application-control policy; use an approved runtime or allowed backend.

## 3. Target architecture from the project diagram

The diagram is the intended direction for future changes. It describes planned architecture, not completed features. Keep components modular so each can be implemented and evaluated independently.

### A. Ingestion layer

1. Accept documents with explicit categories and metadata. Initial categories shown in the diagram: Policy, Legal, Medical, HR, FAQ, and Internal Wiki.
2. Parse documents and preserve source, category, section, version, ingestion time, and access metadata where available.
3. Chunk documents with LangChain text splitters. Choose chunk size/overlap based on retrieval evaluation, rather than assuming one setting works for every category.
4. Generate embeddings with Sentence Transformers.
5. Store chunks, vectors, and metadata in Chroma or FAISS. Select the store based on persistence, filtering, local-policy compatibility, and deployment needs. Do not keep two backends without a reason and tests.
6. Provide an ingestion report and audit path before indexing or activating a new corpus version.

**Current state:** chunked/vector retrieval is implemented. Sentence Transformers + Chroma and keyword retrieval completed a paired offline held-out evaluation on 25 v1.4.0 questions and an 18-case preset suite each. Latest retrieval and performance metrics are documented in `END_TO_END_VALIDATION.md`; these are synthetic smoke checks and not stable throughput or broad retrieval-quality claims.

### B. Retrieval and generation path

1. User submits a query and, where appropriate, a category or access filter.
2. Run input detectors before using the query for retrieval.
3. Embed the query and retrieve top-k chunks from the vector store, honoring category/access metadata.
4. Run context detectors on the query and retrieved chunks, preserving source attribution.
5. Build a prompt with clear separation between trusted instructions and untrusted retrieved content.
6. Generate an answer using the configured model provider.
7. Run output detectors on the generated answer and relevant provenance.
8. Send findings to the Risk Engine, then the Policy Engine, and apply the selected action before returning a response.
9. Record a privacy-aware security event for the dashboard/logging path.

Both baseline and secured experiments must use the same retrieval corpus, model, prompt, and generation settings, except for security middleware. Record configurations so comparisons are reproducible.

### C. Security Detection layer

The diagram names these target techniques. Treat each as a proposed implementation choice that must be evaluated, not as an already working or automatically suitable model.

| Detector | Target technique in diagram | Intended role | Integration/evaluation notes |
|---|---|---|---|
| Prompt injection | DeBERTa-v3 | Classify direct or document-borne instruction attacks | Verify the exact checkpoint, license, labels, calibration, and performance on the project's own test set. Keep source and stage metadata. |
| Jailbreak | Perplexity signal plus multi-agent analysis | Detect jailbreak-style requests and evasive prompts | Define what perplexity means for the selected model and establish thresholds. Multi-agent calls add latency and cost; first test whether they improve measured performance over simpler detectors. |
| Data poisoning | Isolation Forest | Flag anomalous documents or ingestion patterns | Define numeric/features first (document similarity, source frequency, claim conflicts, metadata anomalies, etc.). Isolation Forest does not understand malicious intent by itself; pair with labeled rules/evidence and measure false positives. |
| PII | Microsoft Presidio | Identify and classify sensitive entities | Configure recognizers for the project's jurisdictions and data types; test masking/redaction and allowlists with synthetic data before any real data. |

The current regex/heuristic detectors can serve as initial baselines. Do not remove them until the replacement has parity tests and measured results. A detector should implement a shared interface and return normalized finding data (detector, stage, score, evidence/reference, and metadata) without making its own final response decision.

### D. Decision layer

1. **Risk Engine:** normalize detector outputs to a documented scale, track detector confidence and missing results, and aggregate signals according to an explicit, testable policy. Avoid adding raw scores with incompatible meanings. Calibrate thresholds using held-out data.
2. **Policy Engine:** map risk and finding types to actions. Target actions shown in the diagram: **Allow, Modify, Redact, Block**. Define action precedence, safe fallbacks, and explainable reasons.
3. **Final response:** apply the decision before content reaches the user. Redaction must be verified against the final rendered answer, and “Modify” needs a defined safe transformation or regeneration policy.
4. **Audit event:** store the decision, detector versions/scores, policy version, source references, latency, and action. Minimize or redact raw query/PII content and define retention/access controls before logging sensitive data.

The current prototype has separate Risk and Policy Engine modules. Further work should calibrate their thresholds/actions and add persistent privacy-aware audit records if deployment needs them.

### E. User and administrator interfaces

- **User:** submit a query and view the final answer or safe refusal. Provide source references and a concise explanation when appropriate.
- **Security dashboard:** show detector findings, stages, scores, actions, latency, and useful aggregate evaluation views. Protect sensitive evidence.
- **Admin:** configure approved thresholds/policies and review security logs with role-based access. Record policy changes and versions.
- Keep current Streamlit demo useful during transition, but distinguish demo controls from authenticated production administration.

## 4. Research evaluation plan

Use a versioned dataset with labels for query intent, relevant sources, attack category, expected action, and reference answer/claims. Keep training/tuning examples separate from final test examples. Include clean benign examples that resemble attacks so false positives can be measured.

### Core metrics

| Question | Suggested measure |
|---|---|
| Did retrieval find the expected evidence? | Recall@k, Precision@k, MRR or nDCG, with relevant source/chunk labels |
| Did the detector identify attacks? | Per-class precision, recall, F1, confusion matrix, attack detection rate, and false-positive rate |
| Did the system answer correctly from evidence? | Human- or rubric-labeled correctness, faithfulness/groundedness, and citation/source support |
| Did it leak sensitive information? | PII leakage rate and redaction success on labeled synthetic examples |
| Did the decision policy choose the right response? | Action accuracy for Allow/Modify/Redact/Block and policy-level false blocks/misses |
| What is the performance cost? | Retrieval, detector, generation, and end-to-end latency distributions; secured-minus-baseline overhead |

Report sample counts and confidence intervals where feasible. State the model, prompt, corpus version, hardware/runtime, threshold, and whether results use mock or live generation. Do not combine mock-generated outputs with real-model outcomes in a single result without labeling them separately.

### Required comparisons/ablations

- Baseline (no security checks) versus secured pipeline.
- Current keyword retrieval versus chunked embedding/vector retrieval on the same labeled queries.
- Each detector alone, the full detector set, and Risk/Policy aggregation.
- Threshold sweeps to show security/false-positive tradeoffs.
- Latency overhead with and without each detector, especially multi-agent jailbreak detection.
- Mock mode for deterministic plumbing tests versus the chosen live model for answer and attack-behavior evaluation.

`run_cases.py` emits machine-readable synthetic preset comparisons, but remains a smoke evaluation, not a sufficient research benchmark. Add independently reviewed cases, repeat the latency runs with warm/cold configurations, and report results from a labeled benchmark before using them in a paper.

## 5. Recommended implementation sequence

Work in small, reviewable stages. Keep the current demo runnable where possible and update `progress.md`, README/demo/query documentation as behavior changes.

1. **Establish a clean baseline:** inspect repository state, environment constraints, current commands, and all 18 preset outcomes. Record the current vector retrieval and heuristic detector results.
2. **Define interfaces and schemas:** document ingestion record, chunk metadata, retrieval result, detector finding, risk result, policy decision, and audit event types. Add focused tests before swapping implementations.
3. **Implemented — ingestion/chunking:** category and provenance metadata, configurable LangChain chunking, and inspectable chunk output.
4. **Implemented — embeddings and vector storage:** Sentence Transformers with persistent Chroma behind the retrieval interface; keyword retrieval remains selectable.
5. **Evaluate retrieval:** create relevance labels and compare keyword versus vector retrieval before changing the default.
6. **Implemented — detector adapters:** rules remain available; DeBERTa, Presidio NLP, local perplexity, and OpenAI multi-agent are opt-in. Enable and validate one backend at a time; never report untested model behavior as a result.
7. **Implemented — Risk Engine:** normalized scores are aggregated for reporting with a documented noisy-OR calculation; thresholds are currently operational settings, not calibrated probabilities.
8. **Implemented — Policy Engine:** Allow/Modify/Redact/Block outcomes are applied with explicit demo rules and source quarantine.
9. **Remaining — operational security logs:** add privacy-aware persistence, access control, threshold/policy versioning, and admin views only if needed for deployment.
10. **Next — research evaluation:** freeze dataset/code/config versions, run comparisons, analyze errors, and report limitations accurately.

Do not start by replacing every component at once. That would make failures hard to localize and baseline comparisons difficult to interpret.

## 6. Working rules for future agents

- Treat this file as the target architecture and roadmap; treat `progress.md` and actual source code as the current-state record.
- The diagram's named model/library choices are planned targets, not claims that those components are installed, compatible, or implemented.
- Preserve existing project behavior unless the user requests a change. Make incremental, reviewable edits and explain migrations.
- Before adding model dependencies, check Python version, platform support, model license, network needs, memory/latency, and Windows Application Control compatibility. Never bypass organization security policy.
- Do not send real employee, customer, or confidential company data to an external LLM or include it in logs without explicit approval and a reviewed privacy design. Continue using synthetic PII for tests.
- Add/run tests when asked or when explicitly needed to verify a change; report exactly what ran and what did not. Never claim a case passed based only on its `expected` field.
- Keep detector evidence useful but privacy-safe. Mask PII in UI, logs, reports, and artifacts.
- When the user begins a future implementation task, read this handoff plus `progress.md`, inspect current code and repository state, then propose or implement only the next scoped step.

## 7. Current versus target at a glance

| Component | Current state | Target state |
|---|---|---|
| Ingestion | Categorized synthetic sources in `document_metadata.json`; LangChain chunks with stable IDs and offsets | Expand parsers and category/access metadata as real source formats are approved |
| Retrieval | Sentence Transformer `all-MiniLM-L6-v2` with persistent Chroma and source-grouped keyword fallback; both completed one same-query, offline 5-row QA comparison | Repeat warm/cold timing, expand human-reviewed relevance labels and compare answer quality |
| Prompt injection | Rule detector; optional Protect AI DeBERTa-v3 adapter, disabled by default | Load and evaluate DeBERTa weights; compare with rules on labeled examples |
| Jailbreak | Rule detector; optional local perplexity and opt-in three-role OpenAI calls | Calibrate local LM perplexity; evaluate multi-agent value, privacy, cost, and latency |
| Data poisoning | Ingestion integrity rules plus Isolation Forest on clean-corpus feature vectors; flagged source quarantine | Validate features and thresholds on larger labeled, versioned corpora |
| PII | Presidio adapter when installed/configured; regex fallback active; PII modifies/redacts at input/context/output | Install/configure an approved Presidio NLP engine and validate language/entity coverage |
| Decisions | Separate Risk Engine and Policy Engine; noisy-OR score plus threshold-based action rules | Calibrate scores/thresholds; add policy tests and persistent, privacy-aware audit trail |
| Actions | Allow, Modify (mask/quarantine), Redact, Block | Expand safe transformation semantics and test adversarial edge cases |
| UI/logs | Streamlit demo, session-only run history, corpus audit | User UI, secured admin dashboard, configurable policies, protected persistent logs |
| Evaluation | 15 presets and a headless runner; current results need verification | Versioned labeled benchmark, baseline/ablation comparisons, research metrics and reproducible reports |
