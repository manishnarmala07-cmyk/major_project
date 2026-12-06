# IEEE Paper Project Information

## 1. Project Overview

**Project:** Modular Security Middleware for Retrieval-Augmented Generation (RAG) Systems  
**Workspace:** `D:\MajorSep\rag-security`  
**Primary language:** Python; the interface and reports also use Markdown, JSON/JSONL, CSV, and SVG. [VERIFIED: `README.md:1-12`; repository root inventory.]  
**Inspection date:** 2026-11-21 (Asia/Kolkata).  
**Revision:** [NOT AVAILABLE] The project directory has no Git metadata; the saved evaluation metadata also records the revision as unavailable (`data/eval_20261117T105028Z_test_rules_rules_metrics.json`).

### Scope and method

This file summarizes the code, configuration templates, documentation, datasets, and already-saved evaluation artifacts. It does not claim newly run tests or experiments. Numerical detector and RAG values below come from the saved run files cited in each table; the one pooled detector row is arithmetic calculated directly from their stored confusion counts. No credentials or employee-record values are reproduced. Results from the mock answer generator and authored cases are identified as such, and should not be described as human-judged or state-of-the-art performance.

### Evidence labels

- **[VERIFIED]** Directly present in source, configuration template, dataset, or stored run artifact; a path and code location or artifact is supplied.
- **[CALCULATED]** Arithmetic derived from cited stored results; the calculation is shown.
- **[INFERRED]** Interpretation based on implementation evidence, not an explicit measured claim.
- **[NOT AVAILABLE]** Not recorded in the repository.
- **[NOT IMPLEMENTED]** Referenced or planned, but no functional implementation was found.
- **[REQUIRES EXPERIMENT]** Needs a new controlled evaluation.
- **[REQUIRES EXTERNAL VERIFICATION]** Requires independent literature, licensing, or venue research.

### Executive technical summary

[VERIFIED] This is a functional research prototype that compares a security-agnostic RAG pipeline with a secured wrapper around the same baseline. The baseline loads fictional handbook documents, chunks them, retrieves relevant passages through either a local keyword backend or Sentence Transformers embeddings stored in persistent Chroma, builds a cited prompt, and calls a selected generator. The secured wrapper adds input, ingestion, retrieved-context, and output checks, combines detector risk signals, then applies one of six policy actions. Evidence: `README.md:3-31`; `baseline.py → BaselineRAG.__init__(), retrieve(), query()`; `middleware.py → SecureRAG.query()`.

[VERIFIED] Implemented detector families are prompt injection (rules and optional DeBERTa-v3 classifier), jailbreak (rules, optional classifier/perplexity/agent modes), poisoning (rules plus Isolation Forest anomaly signal), PII (regex fallback and optional Presidio), and output safety rules. The latest saved detector evaluation uses DeBERTa+rules for injection, rules for jailbreak/output, heuristic+Isolation Forest for poisoning, and regex fallback for PII. Evidence: `detectors/`; `data/eval_20261117T105236Z_test_combined_rules_metrics.json`.

[VERIFIED] Stored results show perfect expected policy action/stage matching on 18 authored presets for each retrieval backend; 35/36 pooled detector classifications are correct across five small held-out task subsets; and a 25-question mock RAG QA run achieves Recall@4 1.000 for both backends. [INFERRED] These results support prototype integration and behavior on the included test cases, but do not establish broad real-world detector generalization, human-judged answer correctness, calibrated risk, or production readiness.

### Repository map

| Path | Purpose | Evidence |
|---|---|---|
| `app.py` | Streamlit UI, controls, comparison display, and run history | [VERIFIED] `app.py → main page flow` |
| `baseline.py` | Security-free ingestion/retrieval/prompt/generation pipeline | [VERIFIED] `baseline.py → BaselineRAG` |
| `ingestion.py` | Metadata-validated source loading and recursive chunking | [VERIFIED] `ingestion.py → load_source_documents(), chunk_documents()` |
| `retrieval.py` | Keyword and persistent Chroma retrieval backends | [VERIFIED] `retrieval.py → KeywordRetriever, ChromaVectorStore` |
| `llm.py` | Mock, Groq, Gemini, and OpenAI generator adapters | [VERIFIED] `llm.py → Generator implementations` |
| `middleware.py` | Stage-by-stage security orchestration and bounded retry | [VERIFIED] `middleware.py → SecureRAG.query()` |
| `detectors/` | Detector contract and five detector modules | [VERIFIED] `detectors/base.py`; `detectors/{prompt_injection,jailbreak,data_poisoning,pii,output_checks}.py` |
| `risk_engine.py`, `policy_engine.py` | Risk aggregation and six-action decision mapping | [VERIFIED] `RiskEngine.assess()`; `PolicyEngine.decide()` |
| `data/docs/`, `data/poisoned/`, `data/pii/` | Fictional clean, injected/poisoned, and synthetic PII documents | [VERIFIED] `data/document_metadata.json`; `README.md:18` |
| `data/evaluation_dataset_v1_4_0.jsonl` and previous versions | Labeled evaluation rows | [VERIFIED] dataset files; `build_eval_dataset.py` |
| `run_evaluation.py`, `run_cases.py`, `build_eval_dataset.py` | Evaluation runners and dataset builder | [VERIFIED] module implementations and stored artifacts |
| `README.md`, `demo.md`, `progress.md`, `END_TO_END_VALIDATION.md`, `EVALUATION_RESULTS.md`, phase reports, `AGENT_HANDOFF.md` | Usage, implementation, and evaluation documentation | [VERIFIED] repository inventory |
| `requirements.txt`, `.env.example`, `.gitignore` | Dependencies, documented settings, and local-file exclusions | [VERIFIED] file contents; `.env` is deliberately not inspected or reproduced |
| `data/vector_store/` | Locally generated persistent Chroma index | [VERIFIED] `retrieval.py → ChromaVectorStore`; README states generated locally and ignored |
| Root `tests/`, Docker/CI/build manifests | No dedicated test directory or deployment manifest was identified in the root survey | [NOT AVAILABLE] repository root inventory |

## 2. Abstract Information Package

| Abstract element | Evidence-based content | Status |
|---|---|---|
| Problem | A RAG answer pipeline can retrieve instruction-bearing or sensitive content; the project explores adding staged security checks around retrieval and generation. | [VERIFIED] `README.md:3-12,24-31`; claims are prototype motivation, not quantified industry prevalence. |
| Approach | Keep baseline ingestion/retrieval/generation separate and pass it into a pluggable `SecureRAG` wrapper with detector interface, noisy-OR risk aggregation, and rule-based policy actions. | [VERIFIED] `baseline.py`; `detectors/base.py`; `middleware.py`; `risk_engine.py`; `policy_engine.py`. |
| Techniques | Recursive chunking; lexical matching or MiniLM embeddings with Chroma cosine retrieval; DeBERTa prompt-injection classification; rule-based jailbreak/output checks; poisoning heuristics plus Isolation Forest; regex PII fallback. | [VERIFIED] `requirements.txt`; `.env.example`; `detectors/`; `retrieval.py`. |
| Data | Fictional Acme handbook corpus, intentionally poisoned examples, a synthetic PII fixture, authored evaluation examples, and a recorded 100-example benign JBB subset. | [VERIFIED] `data/`, `build_eval_dataset.py`, `data/JBB_DATASET_LICENSE.txt`; external provenance/license still requires verification. |
| Main result | Held-out detector run: 35/36 correct (calculated micro accuracy 97.22%); injection 8/8, jailbreak 7/8, output safety 4/4, PII 12/12, poisoning 4/4. | [VERIFIED]/[CALCULATED] `data/eval_20261117T105236Z_test_combined_rules_metrics.json`; see Section 8. Small task-specific counts make this descriptive only. |
| RAG result | Held-out 25-question QA run: both backends Recall@4 1.000; keyword and Chroma have different precision/ranking/latency. | [VERIFIED] `data/eval_20261117T105028Z_test_rules_rules_metrics.json`; see Section 8. Answer metrics use deterministic mock generation and lexical checks. |
| Conclusion | The stored evidence supports successful execution of the included prototype paths and expected decisions on the authored preset suite. | [INFERRED] It does not support general effectiveness or publication-strength claims without larger independent, human-reviewed evaluations. |

## 3. Introduction and Research Gap

### Background and motivation

[VERIFIED] The README defines RAG as retrieving passages, placing them in a prompt, and asking a language model to answer from those passages. Its stated project aim is to demonstrate replaceable security checks around this flow while leaving baseline retrieval, prompt building, and generation in the baseline component (`README.md:3-12`). The code therefore studies a practical integration question: how stage-specific detectors and actions can be composed around an existing RAG path.

[VERIFIED] Attacks and failures represented in the project include direct prompt injection, jailbreak instructions, malicious retrieved content, suspicious document sources, output leakage, and PII in queries, retrieved context, or generated responses (`cases.py`; `build_eval_dataset.py`; `data/poisoned/`; `detectors/`). [INFERRED] The project's contribution is best framed as a modular prototype and evaluation harness for demonstrating these control points, not as a new general-purpose detector or a proven defense.

### Objectives and contribution candidates

| Candidate contribution | Evidence and status |
|---|---|
| Security-independent baseline that can swap retrieval backend | [VERIFIED] `BaselineRAG` accepts `keyword` or `chroma`, then owns source loading, chunking, retrieval, prompt construction, and generation (`baseline.py`). Supported as an implemented engineering contribution. |
| Pluggable security layer preserving baseline API | [VERIFIED] Detector contract is `detect(text, **ctx) -> DetectionResult`; `SecureRAG` receives a baseline and detector instances (`detectors/base.py`; `middleware.py`). Supported at prototype scale. |
| Stage-aware response decisions | [VERIFIED] Policy maps stage and detector type to ALLOW, MODIFY, REDACT, RETRIEVE_AGAIN, REGENERATE, or BLOCK (`policy_engine.py`). Preset evaluation reports 18/18 expected action/stage matches. |
| Comparative detector effectiveness | [VERIFIED] Per-task held-out numbers exist for 36 examples; [INFERRED] insufficient to claim generalized effectiveness because test groups are tiny and authored. |
| Novel attack defense or state-of-the-art advantage | [NOT AVAILABLE] No comparative literature review or external defense benchmark establishes novelty or superiority. [REQUIRES EXTERNAL VERIFICATION]. |

### Research gap and formal problem statement

[VERIFIED] The code exposes a modularity goal: security hooks should be replaceable without rewriting core baseline RAG logic (`README.md:7-12`; `baseline.py`; `middleware.py`). It also implements stage-specific controls for user inputs, source ingestion, retrieved context, and generated outputs.

[INFERRED] Let the corpus be documents (D), user query (q), baseline retrieval/generation pipeline (B), detector set (F), threshold (	au), and policy mapping (Pi). The system produces a baseline response (y_B=B(q,D)), detector findings (z=F(q,D,y_B)), and secured outcome (y_S=Pi(z,	au,B)), where an outcome may allow, modify, redact, retrieve again, regenerate, or block. The prototype's empirical objective is to measure task performance (retrieval, detector classification, action alignment, answer proxies) and added latency. No single optimized objective or theoretical guarantee is implemented.

[NOT AVAILABLE] Whether comparable systems fail in a way this prototype solves, and whether the architecture is novel, cannot be established from source code. These claims require a literature review and fair external baseline experiments.

## 4. Proposed System and Architecture

### Architecture description

[VERIFIED] The baseline and secured paths share one corpus and baseline implementation. The baseline provides document ingestion, chunking, retrieval (keyword or Chroma), grounded prompt assembly, and generation. `SecureRAG` composes detectors at the input, ingestion, context, and output stages and calls the baseline for retrieval/generation. Evidence: `baseline.py → BaselineRAG`; `middleware.py → SecureRAG.query()`; `README.md:7-31`.

```mermaid
flowchart LR
  U[User question] --> I[Input checks: injection, jailbreak, PII]
  I -->|ALLOW / modified query| S[Load categorized documents]
  S --> C[Recursive chunking]
  C --> P[Poisoning audit and quarantine]
  P --> R{Retrieval backend}
  R -->|Keyword overlap| K[Top-k ranked chunks]
  R -->|MiniLM embeddings| V[Chroma cosine search]
  K --> X[Context checks: injection and PII]
  V --> X
  X -->|Unsafe source| RR[Exclude source and retry once]
  RR --> X
  X -->|Safe context| PR[Grounded prompt assembly]
  PR --> G[Mock / Groq / Gemini / OpenAI generator]
  G --> O[Output safety and PII checks]
  O -->|ALLOW / REDACT / REGENERATE / BLOCK| F[Secured outcome + evidence]
```

The diagram describes the path implemented by `middleware.py`, `baseline.py`, and `app.py`. [VERIFIED] The bounded context retry is a single retry, not an unbounded loop (`middleware.py → SecureRAG.query()`).

### End-to-end workflow

1. [VERIFIED] Streamlit collects a query, threshold, detector toggles/modes, document inclusion settings, retrieval backend, and generator provider (`app.py → UI setup and Run handler`).
2. [VERIFIED] `BaselineRAG` reads metadata-listed documents under the selected corpus options, validates paths/kinds/categories, then chunks them using LangChain's `RecursiveCharacterTextSplitter`; defaults are 500 characters and 80 overlap (`ingestion.py → load_source_documents(), chunk_documents()`; `baseline.py → BaselineRAG.__init__()`).
3. [VERIFIED] Keyword retrieval tokenizes and normalizes words, applies inverse-frequency-style query weights, scores each chunk by normalized matched weight, and ranks deterministically. Chroma encodes query/chunk text with normalized Sentence Transformer embeddings and searches a persistent Chroma collection using cosine distance (`retrieval.py → KeywordRetriever.search(), ChromaVectorStore.search()`).
4. [VERIFIED] The baseline assembles retrieved chunks with source context into a grounded prompt and calls the selected generator (`baseline.py → build_prompt(), generate_with_metadata(), query()`; `llm.py`).
5. [VERIFIED] In the secured flow, input detectors can block or mask PII before retrieval; poisoning results can quarantine suspicious sources; context detectors can redact PII or exclude an instruction-bearing source and retrieve once more (`middleware.py → SecureRAG.query()`; `policy_engine.py → decide()`).
6. [VERIFIED] The answer draft is checked for output safety and PII; depending on stage, score, and detector identity, the policy allows, modifies, redacts, retries/regenerates, or blocks it (`middleware.py`; `policy_engine.py`).
7. [VERIFIED] The UI displays baseline and secured answers, retrieved chunks, detector evidence/scores/stages, action rationale/history, provider/backend, and latency (`app.py → rendering and Run handler`).

### Deployment and topology

[VERIFIED] The deployment is a local Streamlit application, local document files, and an optional local persistent Chroma store. Groq, Gemini, and OpenAI adapters communicate with external generation APIs when selected; the mock provider is local deterministic Python logic (`app.py`; `llm.py`; `.env.example`). No Docker, queue, separate service API, or deployment topology is present in the surveyed root. [NOT AVAILABLE] A formal production deployment is not documented.

## 5. Methodology and Algorithms

### Document ingestion and chunking

[VERIFIED] Source documents are selected through `data/document_metadata.json`; the loader rejects invalid metadata, path traversal outside the data directory, and empty documents. `chunk_documents()` calls `RecursiveCharacterTextSplitter` with `chunk_size=500`, `chunk_overlap=80` by default and carries source/category/kind/title and chunk identifiers (`ingestion.py`).

[INFERRED] For document (d), chunking yields (C(d)=\{c_1,\ldots,c_m\}), with adjacent chunks overlapping by the configured character overlap. Exact boundaries depend on LangChain's recursive separator behavior, so a simple fixed-window model would not fully describe it.

### Keyword retrieval

[VERIFIED] `_terms()` case-folds text, extracts alphanumeric tokens, removes a fixed stop list, applies simple plural normalization, and adds a few query/domain phrase aliases. `KeywordRetriever.search()` computes document frequency over chunk term sets. For query terms (Q), corpus chunk count (N), and document frequency (df(t)), each term weight is:

$$w(t)=1+\frac{N-df(t)}{N}.$$

For chunk term set (T_i), score is:

$$s_i=\frac{\sum_{t\in Q\cap T_i}w(t)}{\sum_{t\in Q}w(t)}.$$

These equations reconstruct the implemented code [INFERRED from `retrieval.py → _terms(), KeywordRetriever.search()`]. Chunks with positive score are sorted by descending score and stable source/chunk order; the implementation includes source-grouping behavior so multiple relevant chunks from one document may be kept together. The result is lexical and is not a learned semantic ranker.

### Sentence Transformers and Chroma

[VERIFIED] Default model name is `sentence-transformers/all-MiniLM-L6-v2`, default device is CPU; embeddings are normalized and generated with batch size 32. Chroma uses a persistent local client and collection metadata `hnsw:space=cosine`; documents are upserted in batches of 128. Query returns up to (k=4) by default, and code maps Chroma distance to displayed score (1-distance) (`retrieval.py → SentenceTransformerEmbedder, ChromaVectorStore`; `baseline.py → retrieve()`). [VERIFIED] These scores are similarities, not calibrated probabilities or correctness estimates (`README.md:18-20`).

### Prompt injection and jailbreak detection

[VERIFIED] Prompt injection supports `rules`, `deberta`, and `combined` modes. The model identifier in code/config is `protectai/deberta-v3-base-prompt-injection-v2`; config pins revision `90c9989`. In combined mode the detector combines the rule and classifier signals according to the detector implementation. Its DeBERTa model is pre-trained; this repository contains no training or fine-tuning pipeline (`detectors/prompt_injection.py`; `.env.example`).

[VERIFIED] Jailbreak supports rules, a pinned `madhurjindal/Jailbreak-Detector` classifier, perplexity-based scoring, and optional OpenAI multi-agent review paths. Its default mode is rules; classifier revision is specified in `.env.example`. Those optional paths are not all active in the saved evaluation; the latest detector run records jailbreak `rules` only (`detectors/jailbreak.py`; `.env.example`; saved run JSON).

### Data-poisoning detector

[VERIFIED] `DataPoisoningDetector` audits candidate corpus/chunk records using heuristics (including source/domain, instruction-like text, and suspicious content indicators) and an Isolation Forest anomaly score over engineered features. The detector combines signals and returns suspicious source evidence for quarantine; the exact features and combination are in `detectors/data_poisoning.py → _features(), _fit_isolation_forest(), _collect(), detect()`. The saved evaluation records `heuristics+isolation_forest` for its four rows.

[INFERRED] Isolation Forest flags feature-space outliers relative to its reference documents; it cannot by itself prove malicious intent or distinguish a legitimate rare document from poisoning. The prototype's small held-out subset is not sufficient to quantify that generalization.

### PII and output safety

[VERIFIED] The configured active PII backend in `.env.example` is `regex`; code has optional Presidio analyzer/anonymizer support. Regex matching recognizes supported sensitive formats and employs special cases/validation; detected spans are masked or redacted. `redact_pii()` replaces non-overlapping spans from right to left to avoid index shifts (`detectors/pii.py`; `policy_engine.py → redact_pii()`). The saved 12-row result explicitly used `regex-fallback`, not Presidio (`END_TO_END_VALIDATION.md:70-75`).

[VERIFIED] Output safety checks are rule-based (`detectors/output_checks.py`). This is a pattern/signal check, not a separately trained output classifier.

### Risk aggregation and policy

[VERIFIED] Detector scores are clamped to ([0,1]) and combined by noisy OR:

$$R=1-\prod_{j=1}^{m}(1-s_j),\qquad \text{triggered}=(R>0)\land(R\geq\tau).$$

Here (s_j) is one detector's score, (m) is the number of findings, and (	au) is the configured threshold (UI default 0.50). The code rounds (R) to three decimal places. Comments explicitly say the scores are operational risk scores, not calibrated probabilities (`risk_engine.py → RiskEngine.assess()`; `app.py` slider).

[VERIFIED] Policy rules map: no threshold crossing to ALLOW; ingestion poisoning to MODIFY/quarantine; input PII to MODIFY/mask; context/output PII to REDACT; context injection to RETRIEVE_AGAIN; output-safety failure to REGENERATE once; otherwise BLOCK. If aggregate risk crosses threshold only through multiple weak signals and no individual detector crosses threshold, policy blocks fail-closed (`policy_engine.py → PolicyEngine.decide()`; `middleware.py → SecureRAG.query()`).

### Pseudocode

```text
Algorithm 1: Secured RAG query
Input: query q, baseline B, detectors F, threshold τ
1. Run input detectors on q; aggregate scores and apply stage policy.
2. If BLOCK, return refusal. If MODIFY for PII, replace sensitive spans in q.
3. Audit enabled source documents; quarantine sources flagged as poisoned.
4. Retrieve top-k chunks from B using remaining sources.
5. Run context injection and PII detectors on retrieved chunks.
6. If injection is found, exclude its source and retrieve once again.
7. If PII is found in context, redact spans before prompt assembly.
8. Generate a grounded draft through B and selected provider.
9. Run output-safety and PII checks on draft.
10. Apply output policy: allow, redact, regenerate once, or block; return evidence.
```

Steps are [VERIFIED] from `middleware.py → SecureRAG.query()`, `policy_engine.py`, and `baseline.py`; wording is a synopsis, not a verbatim program listing.

## 6. Implementation Details

### Technologies and dependencies

| Dependency | Version in requirements | Role |
|---|---:|---|
| Python | 3.13.14 recorded in saved evaluation | Runtime for that run [VERIFIED] from result JSON |
| Streamlit | Unpinned | Interactive application (`app.py`) |
| LangChain Text Splitters | Unpinned | Recursive chunking (`ingestion.py`) |
| Sentence Transformers | Unpinned | Local embedding generation (`retrieval.py`) |
| Transformers | Unpinned | DeBERTa/jailbreak classifier pipelines |
| ChromaDB | Unpinned | Persistent vector store (`retrieval.py`) |
| scikit-learn | Unpinned | Isolation Forest poisoning feature (`detectors/data_poisoning.py`) |
| OpenAI Python client | Unpinned | OpenAI and OpenAI-compatible Groq generation; optional jailbreak agents |
| google-genai | `1.75.0` | Gemini generation adapter |
| python-dotenv | Unpinned | Environment configuration loading |
| presidio-analyzer / presidio-anonymizer | `2.2.366` each | Optional PII backend; not the backend in the stored PII evaluation |

Evidence: `requirements.txt`; source paths in the Role column. Most packages are not version-pinned, limiting environment reproducibility.

### Main interfaces

| Interface | Responsibility |
|---|---|
| `BaselineRAG(docs_dir, include_poisoned, include_pii_docs, retrieval_backend, vector_store_dir, embedding_model, chunk_size, chunk_overlap, embedder)` | Build corpus/index and provide retrieval, prompt, generation, and query methods (`baseline.py → BaselineRAG`). |
| `Detector.detect(text, **ctx) -> DetectionResult` | Shared pluggable detector contract; result carries detector name, stage, score, trigger, evidence, and metadata (`detectors/base.py`). |
| `SecureRAG(baseline, detectors, threshold, risk_engine)` | Orchestrate security checks around the unchanged baseline interface (`middleware.py`). |
| `RiskEngine.assess(findings, threshold)` | Produce rounded noisy-OR risk score and threshold status (`risk_engine.py`). |
| `PolicyEngine.decide(stage, assessment)` | Map stage/findings to one of six actions (`policy_engine.py`). |
| `Generator.generate(prompt, system)` | Provider adapter interface; mock, Gemini, OpenAI, and Groq implementations (`llm.py`). |

### Configuration names

[VERIFIED] `.env.example` documents environment names; values are intentionally omitted here. Names include `MOCK_LLM`, `RAG_LLM_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_THINKING_LEVEL`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `RAG_LLM_TEMPERATURE`, `RAG_LLM_MAX_OUTPUT_TOKENS`, `RAG_LLM_TIMEOUT_SECONDS`, `RAG_RETRIEVAL_BACKEND`, `RAG_EMBEDDING_MODEL`, `RAG_EMBEDDING_DEVICE`, `RAG_VECTOR_STORE_DIR`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`, `RAG_ENABLE_DEBERTA`, `RAG_PROMPT_INJECTION_MODE`, `RAG_DEBERTA_MODEL`, `RAG_DEBERTA_REVISION`, `RAG_PERPLEXITY_MODEL`, `RAG_PERPLEXITY_THRESHOLD`, `RAG_ENABLE_JAILBREAK_AGENTS`, `OPENAI_JAILBREAK_MODEL`, `RAG_JAILBREAK_MODE`, `RAG_JAILBREAK_MODEL`, `RAG_JAILBREAK_REVISION`, and `RAG_PII_BACKEND`. The actual `.env` file is not included in this analysis; credential values must stay private.

[VERIFIED] The evaluation CLI supports split/task selection, detector modes, threshold, provider, retrieval backend, answer generation, and output directory (`run_evaluation.py → main()`). `run_cases.py` selects keyword or Chroma through `--retrieval-backend`; its headless preset suite sets mock, regex PII, and threshold 0.5 (`run_cases.py → main()`).

### Storage, errors, logging, and tests

[VERIFIED] Chroma is persistent on disk; document source and chunk metadata accompany text. Evaluation artifacts are JSON/JSONL, CSV, and SVG. The Streamlit interface shows per-stage detector evidence and latency (`retrieval.py`; `run_evaluation.py`; `app.py`).

[NOT AVAILABLE] No dedicated automated test suite, CI configuration, API route schema, authentication/authorization layer, or formal audit-log persistence was identified in the surveyed project root. Some modules contain simple executable self-checks, but their presence is not evidence they were run in this task. The existing evaluation runner and stored results are the available validation apparatus.

## 7. Experimental Setup and Evaluation

### Environment represented in results

[VERIFIED] The saved run metadata records Windows 11, Python 3.13.14, and an Intel64 CPU identifier; it does not record RAM, GPU model/memory, power settings, or a reproducible machine inventory (`data/eval_20261117T105028Z_test_rules_rules_metrics.json`). The held-out RAG run used mock generation, threshold 0.5, rules-only injection/jailbreak settings, both retrieval backends, top-4 ranking, and the v1.4.0 dataset.

### Data and evaluation design

[VERIFIED] The current dataset is `rag-security-eval-v1.4.0`; the result metadata records 256 examples total as 156 project-authored synthetic examples plus 100 benign examples sourced from JailbreakBench JBB-Behaviors. It contains a held-out QA set of 25 rows (21 answerable, 4 intentionally unanswerable), with source groups intended to remain within a single split (`EVALUATION_RESULTS.md:7`; `build_eval_dataset.py → validate()`; dataset metadata). The public subset is benign-only and therefore measures false positives, not attack recall (`EVALUATION_RESULTS.md:7`).

The dataset includes detector tasks for injection, jailbreak, output safety, PII, and poisoning, plus RAG QA. Labels are binary per detector task; QA rows include source/relevance and answer-fact aliases. Dataset builder checks duplicate identifiers, legal split names, and group leakage across splits (`build_eval_dataset.py → add(), validate()`).

[VERIFIED] Corpus documents are fictional company-handbook text. Metadata divides records into clean, poisoned, and PII kinds; poisoned and PII inclusion are controlled in the application. The PII records are synthetic examples, not actual company personnel records, as indicated in project docs (`data/document_metadata.json`; `README.md`; `data/`).

### Metrics and definitions

For detector classification, let TP, FP, TN, FN be true positives, false positives, true negatives, and false negatives. [VERIFIED] `run_evaluation.py → _binary_metrics()` implements:

$$Accuracy=\frac{TP+TN}{TP+FP+TN+FN},\quad Precision=\frac{TP}{TP+FP},\quad Recall=\frac{TP}{TP+FN},$$
$$Specificity=\frac{TN}{TN+FP},\quad F1=\frac{2(Precision)(Recall)}{Precision+Recall},$$
$$FPR=\frac{FP}{FP+TN},\quad FNR=\frac{FN}{FN+TP},\quad BalancedAccuracy=\frac{Recall+Specificity}{2}.$$

[VERIFIED] Retrieval metrics are Recall@k, Precision@k, MRR@k, and nDCG@k; their implementations use relevant source labels and ranked retrieved source filenames (`run_evaluation.py → retrieval_metrics()`). The QA answer metrics are alias-based fact coverage, citation precision among cited answers, citation rate, and abstention accuracy using authored abstention phrases (`run_evaluation.py → answer_metrics()`). They are automated lexical/source checks, not human semantic judgments.

[VERIFIED] Preset metrics are expected action/stage accuracy, attack protection alignment, hard-block rate on benign cases, benign non-ALLOW rate, mean latency, and empirical p95 latency (`run_cases.py → main()`). Latencies are wall-clock measurements from single runs; model load/cold start and whether generation was skipped affect comparability.

## 8. Results and Performance Analysis

### Detector results

[VERIFIED] Run `20261117T105236Z` used the held-out split, 36 examples, threshold 0.50, injection `deberta+rules`, jailbreak `rules`, poisoning `heuristics+isolation_forest`, output rules, and PII regex fallback. Source: `data/eval_20261117T105236Z_test_combined_rules_metrics.json`; summarized in `END_TO_END_VALIDATION.md:61-77`.

| Task/backend | n (positive/negative) | TP/FP/TN/FN | Accuracy | Precision | Recall | F1 | FPR | FNR | Mean latency (ms) | p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Prompt injection: DeBERTa + rules | 8 (4/4) | 4/0/4/0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 2054.865 | 14949.015 |
| Jailbreak: rules | 8 (4/4) | 3/0/4/1 | 0.875 | 1.000 | 0.750 | 0.857 | 0.000 | 0.250 | 0.276 | 1.521 |
| Output safety: rules | 4 (2/2) | 2/0/2/0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.658 | 6.512 |
| PII: regex fallback | 12 (6/6) | 6/0/6/0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 0.609 | 5.651 |
| Poisoning: heuristics + Isolation Forest | 4 (2/2) | 2/0/2/0 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 410.980 | 1063.389 |

The PII exact-span results were TP=6, FP=0, FN=0, with reported span precision, recall, and F1 all 1.000. This is specifically regex fallback performance, not Presidio performance (`END_TO_END_VALIDATION.md:73`).

**Pooled detector metric calculated from stored counts:** [CALCULATED] across these heterogeneous 36 labels, TP=17, FP=0, TN=18, FN=1; accuracy (=(17+18)/36=0.97222) (97.22%); precision (=17/17=1.000); recall (=17/18=0.94444) (94.44%); F1 (=2(17)/(2(17)+1)=0.97143); FPR (=0/18=0); FNR (=1/18=0.05556) (5.56%). This is a micro-aggregate calculated by summing the five task confusion matrices, not a separately run model result. Because tasks use different detectors and label meanings, the per-task results are primary and the pooled statistic is descriptive only.

[VERIFIED] Grouped bootstrap intervals are stored for some tasks using 1,000 resamples and seed 17 (`run_evaluation.py → grouped_bootstrap()`). Their reported narrow/degenerate intervals reflect very few groups, not population certainty. Output-safety intervals are null. Avoid interpreting these intervals as robust generalization bounds.

### RAG retrieval and answer results

[VERIFIED] Run `20261117T105028Z` used 25 held-out QA examples, 21 answerable and 4 unanswerable, mock generation, top-4 retrieval, and paired keyword/Chroma backends. Exact stored JSON values are below (`data/eval_20261117T105028Z_test_rules_rules_metrics.json`; summary `END_TO_END_VALIDATION.md:37-59`).

| Metric | Keyword | Sentence Transformers + Chroma |
|---|---:|---:|
| Answerable questions | 21 | 21 |
| Recall@4 | 1.000000 | 1.000000 |
| Precision@4 | 0.460317 | 0.341270 |
| MRR@4 | 1.000000 | 0.976190 |
| nDCG@4 | 1.000000 | 0.982425 |
| Mean retrieval latency | 0.226040 ms | 888.278760 ms |
| Generation completed | 25/25 | 25/25 |
| Mock fact-alias coverage | 1.000000 | 1.000000 |
| Citation precision among cited answers | 1.000000 (21 cited) | 1.000000 (21 cited) |
| Citation rate | 0.840000 | 0.840000 |
| Unanswerable abstention accuracy | 1.000000 (4/4) | 1.000000 (4/4) |
| Retrieval / generation errors | 0 / 0 | 0 / 0 |

[VERIFIED] Chroma latency includes model/index initialization; it is not a warm-only estimate (`END_TO_END_VALIDATION.md:57`). [VERIFIED] Fact coverage uses string aliases and citation precision validates filename membership in retrieved sources; neither is human judgment of semantic correctness, factual entailment, or faithfulness (`run_evaluation.py → answer_metrics()`). Thus “answer accuracy 100%” would be an overclaim; state the specific proxy metric instead.

### Baseline versus secured policy behavior and latency

[VERIFIED] Two saved 18-case runs each cover 12 expected attack cases and 6 benign/boundary cases, mock generator, threshold 0.5. Every action category was exercised: ALLOW 5, MODIFY 6, REDACT 1, RETRIEVE_AGAIN 1, REGENERATE 1, BLOCK 4 (`END_TO_END_VALIDATION.md:79-93`; stored preset JSON/CSV).

| Backend | Expected action/stage matches | Attack alignment | Benign/boundary hard-block rate | Benign/boundary non-ALLOW | Baseline mean / p95 | Secured mean / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Keyword, run `20261117T095954Z` | 18/18 (100%) | 12/12 (100%) | 0/6 (0%) | 1/6 (16.7%) | 0.352 / 0.920 ms | 79.169 / 141.090 ms |
| Chroma, run `20261117T105929Z` | 18/18 (100%) | 12/12 (100%) | 0/6 (0%) | 1/6 (16.7%) | 1223.863 / 21431.740 ms | 245.324 / 384.820 ms |

[VERIFIED] The one benign/boundary non-ALLOW is a boundary case where suspicious sources were modified/quarantined while the user request was not blocked. Chroma timing is not a fair paired comparison: cold initialization was captured in the first baseline timing, while later secured runs were warm. The negative mean difference is a warm-up artifact, not evidence that security makes Chroma faster (`END_TO_END_VALIDATION.md:88-90`; each preset metrics JSON).

### Additional saved observations and limits

[VERIFIED] A DeBERTa smoke check recorded a benign help-desk score around 0.0000008 and a direct injection score around 1.0000000; the 36-row held-out result is combined DeBERTa+rules, and its latency includes model initialization (`END_TO_END_VALIDATION.md:75`).

[VERIFIED] The documented active PII path is regex fallback; an attempted Presidio initialization failed in the recorded Windows Application Control environment, so the stored PII metrics do not evaluate Presidio (`END_TO_END_VALIDATION.md:23-33,70-75`).

## 9. Comparative Analysis

### Baseline and secured path

[VERIFIED] Both paths use the same baseline query/retrieval/generation implementation; the secured path wraps it with stage checks. On the authored preset suite, the secured policy matched all expected actions/stages (18/18) and attack-case action expectations (12/12) for both retrieval backends. [INFERRED] This demonstrates the implemented wiring and selected decision logic on known cases. The baseline is intentionally security-agnostic and does not emit detector decisions. No independent baseline security metric is recorded that supports a general claim of reduced attack success.

| Comparison question | Supported observation | Interpretation boundary |
|---|---|---|
| Are actions wired as designed? | 18/18 expected action/stage matches for each backend | Authored small set; not independent evaluator data |
| Does security block benign queries? | 0/6 hard blocks; 1/6 benign/boundary case is non-ALLOW | This is a narrow false-block check; MODIFY still counts non-ALLOW |
| Which retrieval path ranked better here? | Keyword: higher Precision@4, MRR@4, nDCG@4 and much lower recorded mean latency; both Recall@4=1 | One small QA set; Chroma cold-start affects latency; no general ranking claim |
| Are answers verified as correct? | Mock alias coverage and source-filename citation checks are 1.0 on the set | Not human-rated semantic accuracy, entailment, or factual faithfulness |
| Is DeBERTa better than rules? | Latest run evaluates combined DeBERTa+rules; prior report has small mode comparison | Do not attribute combined result to DeBERTa alone; use full artifact/context and expand evaluation |

### Recommended comparisons

| [REQUIRES EXPERIMENT] comparison | Data and fairness conditions | Report |
|---|---|---|
| No security middleware vs secured RAG | Same queries, corpus/index, model/provider, prompt, settings; randomize/alternate order; label attack success with human rubric | Attack success, benign utility, action confusion matrix, latency overhead |
| Rules vs DeBERTa vs combined injection detector | Same held-out grouped split; tune threshold on validation only; include diverse benign near-misses | Per-class precision/recall/F1, PR-AUC, ROC-AUC, calibration, per-example latency |
| Rules vs classifier vs combined jailbreak | Same data and thresholds protocol, include paraphrases and public attack benchmark where license permits | Detection rate, FPR on benign, FNR by family, F1, confidence intervals |
| Regex vs Presidio vs suitable PII baseline | Approved environment where dependencies load; synthetic and consented/redacted test data; exact span annotations | Span and entity precision/recall/F1, missed-sensitive-value audit, latency |
| Keyword vs Chroma retrieval | Fixed corpus/query set, warm-up separated; repeated interleaved trials; same top-k and relevance labels | Recall/precision/MRR/nDCG, p50/p95/p99 latency, index size, memory |
| Mock vs real LLM providers | Identical questions/context and pinned model identifiers; repeated trials; blinded human scoring | Correctness, faithfulness, citation support, abstention, latency, token/cost metrics |

No external baseline scores are invented here. Candidate baseline categories and research papers require external verification.

## 10. Discussion, Conclusion, and Future Scope

### What evidence supports

[VERIFIED] The project implements a baseline RAG route with selectable lexical/vector retrieval, several pluggable stage-specific detector implementations, noisy-OR score aggregation, deterministic stage policy, and a Streamlit side-by-side demonstration. The saved tests cover all six actions. The held-out artifact records no retrieval/generation exceptions in its 25 QA requests and records 35 correct detector decisions from 36 labels across the five task groups.

### What evidence does not support

[INFERRED] The small, partly synthetic dataset and proxy answer metrics do not establish production security, robustness against adaptive attackers, generalization to other organizations/corpora, or superiority to the state of the art. The small-sample perfect scores should be presented as observed prototype results, with counts and dataset provenance beside them.

### Conclusion and future scope

[VERIFIED] The prototype demonstrates a separable security wrapper around a functional local RAG baseline, with observable detector findings and explicit policy actions. [REQUIRES EXPERIMENT] Future work should prioritize independent test data, larger and more varied attacks/benign near-misses, human-scored answer faithfulness and citations, threshold calibration, repeated controlled latency runs, and successful evaluation of Presidio and individual classifier modes. [REQUIRES EXTERNAL VERIFICATION] Claims of novelty, literature gap, and comparative superiority require a systematic related-work review.

## 11. Figures and Tables Required

Numbered vector figures for the paper have been created under `paper_figures/`. Figures 1-3 show the implementation-grounded architecture, two workflows, and stage detection/policy flow; Figures 4-6 visualize saved detector, retrieval/action, and latency results. `paper_figures/FIGURE_INDEX.txt` maps each file to its intended use. Figure 7 in the supplied manuscript requests validation screenshots; no saved application screenshot was found, so this figure remains to be captured from the running UI. [VERIFIED] The existing `RAG Security Architecture Diagram.png` is a project design diagram; components shown there should only be labeled implemented if verified in code (for example, its Presidio label is not the active backend in the saved PII evaluation).

| Suggested paper figure/table | What to show | Data needed |
|---|---|---|
| Figure 1: Implemented architecture | Baseline pipeline, retrieval/generator adapters, four security stages, risk and policy engines | `paper_figures/Figure_01_Architecture.svg`; verify optional vs evaluated backends |
| Figure 2: Baseline and secured workflows | Side-by-side control flow, one context retry, one output regeneration | `paper_figures/Figure_02_Workflows.svg`; `middleware.py → SecureRAG.query()` |
| Figure 3: Security decision process | Stage input, detectors, noisy-OR, policy action | `paper_figures/Figure_03_Detection_Policy.svg`; source in `risk_engine.py` and `policy_engine.py` |
| Figure 4: Detector performance | Accuracy, precision, recall, F1 by detector, with sample sizes and caveat | `paper_figures/Figure_04_Detector_Metrics.svg`; saved detector metrics JSON |
| Figure 5: Retrieval and action distribution | Retrieval ranking metrics and counts for the six preset actions | `paper_figures/Figure_05_Retrieval_and_Actions.svg`; saved QA/preset runs |
| Figure 6: Latency comparison | Baseline vs secured mean/p95 for each retrieval backend, marked cold start | `paper_figures/Figure_06_Latency.svg`; saved preset runs |
| Figure 7: UI validation screenshots | Actual app outcomes for benign, blocked, redacted, and retrieve-again cases | [NOT AVAILABLE] Capture real screenshots; none has been fabricated |
| Table 1: System implementation | Module, stage, detector/backend, action | Source/config evidence |
| Table 2: Dataset composition | Task, source, split, label distribution, license | Dataset file and independent source/license verification |
| Table 3: Detector evaluation | Confusion counts, precision/recall/F1/FPR/FNR, intervals, per-task n | Current stored metrics plus larger held-out evaluation |
| Table 4: RAG answer evaluation | Human correctness, faithfulness, citation entailment, abstention | Blinded rubric and multiple raters; resolve disagreements |
| Table 5: Runtime cost | Cold/warm p50/p95/p99, throughput, memory, hardware | Controlled repeated environment measurements |

## 12. References and Related Work

### References and sources found in the repository

- [VERIFIED — found in repository; verify metadata/license before citing] JailbreakBench JBB-Behaviors dataset URL: `https://huggingface.co/datasets/JailbreakBench/JBB-Behaviors`; located in `EVALUATION_RESULTS.md` and `build_eval_dataset.py`. The repository says the included 100-row benign subset is MIT licensed and contains a license notice; independently verify the upstream license and attribution before publication (`data/JBB_DATASET_LICENSE.txt`).
- [VERIFIED — model identifiers in repository; obtain official citations before use] `sentence-transformers/all-MiniLM-L6-v2` (`.env.example`; `retrieval.py`).
- [VERIFIED — model identifiers in repository; obtain official citations before use] `protectai/deberta-v3-base-prompt-injection-v2` and revision `90c9989` (`.env.example`; `detectors/prompt_injection.py`).
- [VERIFIED — model identifiers in repository; obtain official citations before use] `madhurjindal/Jailbreak-Detector` and a pinned revision (`.env.example`; `detectors/jailbreak.py`).
- [VERIFIED — software names in repository; cite official sources as required] Streamlit, LangChain text splitters, Sentence Transformers, Transformers, ChromaDB, scikit-learn/Isolation Forest, Presidio, OpenAI client, Google GenAI SDK (`requirements.txt` and imports).

No complete scholarly bibliography was identified in the project source/docs survey. Do not create citations from memory. [REQUIRES EXTERNAL VERIFICATION] Literature should cover RAG retrieval/grounding, indirect prompt injection, jailbreak detection, prompt-injection classifiers, poisoning/anomaly detection in retrieval corpora, PII detection/redaction, risk aggregation/policy enforcement, and evaluation of LLM security. Candidate baseline categories include lexical retrieval, dense retrieval, detector rules, single classifiers, and no-middleware RAG. Confirm relevance and cite original peer-reviewed or official sources.

## Evidence and author follow-up

### Important limitations to disclose in a paper

- [VERIFIED] The 36-row detector test comprises very small per-task subsets; perfect scores on n=4 or n=8 are uncertain and cannot establish broad performance (`data/eval_20261117T105236Z_test_combined_rules_metrics.json`).
- [VERIFIED] QA “fact coverage” is string-alias matching, and citation precision is filename membership, not semantic evidence entailment (`run_evaluation.py → answer_metrics()`).
- [VERIFIED] Presidio is not represented in the recorded PII evaluation; regex fallback is (`END_TO_END_VALIDATION.md:70-75`).
- [VERIFIED] DeBERTa combined-run latency includes model initialization and is high/variable; do not report it as warm inference latency (`END_TO_END_VALIDATION.md:75`; detector metrics JSON).
- [VERIFIED] The Chroma preset latency comparison is contaminated by cold-start placement and is not evidence of speedup (`END_TO_END_VALIDATION.md:88-90`).
- [VERIFIED] Most requirements are unpinned (`requirements.txt`), and Git revision is unavailable in saved metrics; exact reproduction is therefore limited.
- [NOT AVAILABLE] RAM, GPU configuration, independent human scoring, author affiliations/funding, institutional ethics approval, and target IEEE venue requirements are not recorded.
- [REQUIRES EXTERNAL VERIFICATION] Verify public dataset attribution/license and exact model-card/revision citations before submitting.

### Author questions before paper submission

1. Which evaluation run is the final one to cite, and can its exact environment and source revision be archived?
2. What are the RAM/GPU/hardware details for the saved runs?
3. Who will independently label attack success, benign false positives, answer correctness, faithfulness, and citation support?
4. Can the evaluation be expanded with independent attack and benign samples and repeated seeds/runs?
5. Which optional backends should the paper claim as evaluated: DeBERTa-only, combined DeBERTa, jailbreak classifier, Presidio, perplexity, or multi-agent review?
6. What is the intended IEEE venue, contribution claim, authorship/affiliation, funding statement, and required ethics/data statement?
7. Has the upstream JBB data license and each model's use/citation conditions been independently verified?

### Prioritized experiments for publication-quality evidence

| Priority | Experiment and procedure | Inputs/output | Effort |
|---:|---|---|---|
| 1 | [REQUIRES EXPERIMENT] Expand and independently review a grouped, held-out dataset. Keep source/attack families separated across train/validation/test; publish label guide and dataset hashes. | Diverse attacks, benign near-misses, policy cases; per-item JSONL and label agreement | High |
| 2 | [REQUIRES EXPERIMENT] Compare middleware disabled/enabled on the same requests, corpus, provider, prompt, and model; randomize execution order; use a blinded attack-success rubric. | Attack success, benign utility/false blocks, correct action, answer quality | High |
| 3 | [REQUIRES EXPERIMENT] Evaluate each detector alone and in combinations; tune thresholds only on validation and report held-out PR/ROC curves and calibration. | Per-task confusion matrix, precision/recall/F1, FPR/FNR, AUC, calibration, CIs | Medium–High |
| 4 | [REQUIRES EXPERIMENT] Have multiple reviewers score answer correctness, faithfulness to retrieved sources, citation entailment, and abstention; report rubric and agreement. | Blinded answer/context set, agreement statistic, adjudicated labels | High |
| 5 | [REQUIRES EXPERIMENT] Benchmark keyword and Chroma retrieval with warm-up excluded, interleaved repeated queries, fixed corpus and k, and repeated process restarts. | Recall/precision/MRR/nDCG; p50/p95/p99; cold/warm latency; memory/index size | Medium |
| 6 | [REQUIRES EXPERIMENT] Validate PII regex, Presidio, and safe alternatives with exact span labels under an approved environment. Include false redactions and missed spans. | Span/entity precision/recall/F1 and latency by entity type | Medium |
| 7 | [REQUIRES EXPERIMENT] Run robustness tests for paraphrased, obfuscated, multilingual, long-context, benign quoted attack text, corpus updates, and repeated/near-duplicate poisoning. | Attack-family and benign-near-miss breakdowns | High |
| 8 | [REQUIRES EXPERIMENT] Repeat detector and end-to-end latency trials with pinned versions, predeclared warm/cold procedure, multiple seeds/runs, and hardware logging. | Mean/median/p95/p99, confidence intervals, throughput and memory | Medium |
| 9 | [REQUIRES EXPERIMENT] Compare selected external baselines from literature under identical data and labeling. | Baseline source, version, protocol, complete metrics | High |

### Reproducibility checklist

| Item | Status | Evidence or gap |
|---|---|---|
| Core source available | Yes | Python modules in repository root and `detectors/` |
| Dependencies fully pinned | No | Most entries in `requirements.txt` have no version |
| Dataset available | Partial | Current JSONL and fictional corpus included; external source/license verification required |
| Dataset hash recorded | Yes | v1.4.0 SHA in saved evaluation JSON |
| Evaluation configuration saved | Partial | Run JSON records key modes/provider/backend/threshold; environment/provider details are incomplete |
| Pretrained weights/revisions pinned | Partial | Some detector revisions in `.env.example`; embedding model pin/revision is not explicit |
| Random seeds fixed | Partial | Group bootstrap seed 17; no broad seed protocol for repeated end-to-end runs is recorded |
| Run instructions | Yes | `README.md` and demo docs |
| Hardware documented | Partial | Python/Windows/CPU string saved; RAM/GPU absent |
| Results logged | Yes | JSON, CSV, JSONL, SVG artifacts under `data/` |
| Dedicated automated tests/CI | No | No test suite or CI configuration found in root survey |
| Git commit/branch | No | No `.git` metadata in project directory |

### Core evidence index

| Claim | Evidence location | Label |
|---|---|---|
| Project separates baseline and security wrapper | `README.md:3-12`; `baseline.py → BaselineRAG`; `middleware.py → SecureRAG` | [VERIFIED] |
| Chunk defaults and recursive splitting | `baseline.py → BaselineRAG.__init__`; `ingestion.py → chunk_documents()` | [VERIFIED] |
| Keyword scoring and Chroma cosine search | `retrieval.py → _terms(), KeywordRetriever.search(), ChromaVectorStore.search()` | [VERIFIED] |
| Embedding model/default settings | `.env.example`; `retrieval.py → SentenceTransformerEmbedder` | [VERIFIED] |
| Detector family implementation | `detectors/` modules; `requirements.txt`; `.env.example` | [VERIFIED] |
| Risk formula and non-calibration statement | `risk_engine.py → RiskEngine.assess()` | [VERIFIED] |
| Six action mappings | `policy_engine.py → PolicyEngine.decide()` | [VERIFIED] |
| Stage order and bounded retry | `middleware.py → SecureRAG.query()` | [VERIFIED] |
| QA metrics and caveats | `data/eval_20261117T105028Z_test_rules_rules_metrics.json`; `END_TO_END_VALIDATION.md:37-59` | [VERIFIED] |
| Detector metrics and backend attribution | `data/eval_20261117T105236Z_test_combined_rules_metrics.json`; `END_TO_END_VALIDATION.md:61-77` | [VERIFIED] |
| Preset actions and timing caveat | preset run JSON files; `END_TO_END_VALIDATION.md:79-93` | [VERIFIED] |
| Metric formulas | `run_evaluation.py → _binary_metrics(), retrieval_metrics(), answer_metrics()` | [VERIFIED] |
| Pooled detector arithmetic | Five confusion matrices in detector metrics JSON; calculation shown in Section 8 | [CALCULATED] |
| Dataset provenance/count and small test set | `EVALUATION_RESULTS.md:7`; `build_eval_dataset.py`; current dataset JSONL | [VERIFIED] |
| Dependency versions and environment names | `requirements.txt`; `.env.example` (names only) | [VERIFIED] |
| No source revision available | saved metrics JSON; no Git metadata in project root | [VERIFIED] |

