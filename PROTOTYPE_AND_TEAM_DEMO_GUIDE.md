# Prototype Guide and Five-Person Demonstration Plan

This guide describes the current prototype in this repository. It is a local research/demo prototype, not a production security product. The implementation details below reflect the current Streamlit interface, RAG pipeline, and middleware.

## 1. What problem does the prototype address?

A retrieval-augmented generation (RAG) assistant answers questions using retrieved documents. Retrieval can improve grounding, but unsafe instructions may arrive in the user's question, be embedded in a knowledge-base document, appear in retrieved context, or leak into a generated answer. A plain RAG pipeline does not itself inspect those risks.

This project demonstrates two paths over the same local handbook corpus:

- **Baseline RAG:** retrieves relevant passages and generates an answer without security middleware.
- **Secured RAG:** wraps the same baseline operations with configurable detectors, a risk summary, and policy actions at pipeline stages.

The prototype demonstrates the architecture and workflow. It does not prove that the detectors catch all attacks or that the system is ready for real company data.

## 2. What is the knowledge base?

The knowledge base is the set of text documents under `data/`, selected using `data/document_metadata.json`. The documents are fictional Acme Corp handbook material. The manifest gives each document a category and a kind (`clean`, `poisoned`, or `pii`). Optional poisoned and synthetic PII documents are excluded unless enabled in the sidebar.

The ingestion pipeline validates the manifest and paths, loads enabled documents, and uses LangChain's `RecursiveCharacterTextSplitter` to create traceable chunks. Chunk metadata retains the source, category, title, chunk index, and stable identifier. Sentence Transformers creates embeddings; Chroma stores and searches them. A keyword backend is also available as a comparison/fallback.

The retrievable knowledge is only what is in those local documents. It is not a connection to an Acme system, a live help desk, the internet, or a general company database. If the answer is absent from the corpus, this prototype cannot retrieve it as handbook evidence.

## 3. Request flow: question to displayed result

1. The user chooses a preset or enters a custom query and selects the corpus and detector settings.
2. The baseline loads enabled source documents, splits and embeds them, and retrieves top matching chunks. Chroma is the target architecture; keyword search is offered for comparison.
3. The baseline builds a prompt from the question and retrieved chunks, then calls the configured generator.
4. The secured wrapper first checks the query at the **input** stage. For example, PII may be masked, while prompt-injection or jailbreak signals may cause a block.
5. At the **ingestion** stage, enabled corpus checks inspect the documents. A suspicious source can be quarantined from the secured retrieval results.
6. The secured path retrieves passages and inspects them at the **context** stage. Detected PII can be redacted; unsafe instructions can be blocked.
7. It generates an answer using the same baseline retrieval/generation methods, then checks the answer at the **output** stage for selected leakage/compliance signals or PII.
8. The Risk Engine summarizes detector scores for the UI. The Policy Engine applies the relevant action: **ALLOW**, **MODIFY**, **REDACT**, or **BLOCK**.
9. The UI shows both answers, evidence chunks, security findings, actions, and measured latency.

The middleware composes around the baseline's public pipeline methods; the baseline itself remains usable without detector checks. This is an architectural separation in the code, not proof that every production integration will be non-invasive.

## 4. What generation and detectors are actually used?

### Answer generation

With **Use mock LLM** checked (the default), the app uses deterministic Python logic for the safe, key-free demonstration. Some preset attack cases intentionally produce unsafe-looking output so the output detector can be demonstrated. This is **not a local language model** and should be called a mock generator in a presentation. With mock mode off, an OpenAI API path is available if a valid key, access, network, and configuration are supplied.

### Security checks

The modular detector interface allows checks to be plugged into pipeline stages. Current implementation includes rule-based prompt-injection, jailbreak, output-safety, and PII checks, plus an ingestion-level data-poisoning audit using rules and Isolation Forest features. Optional DeBERTa, Presidio, local perplexity, and OpenAI multi-agent backends require additional setup and have not all been validated as model-backed detectors. Do not describe the defaults as trained models: most default detection is rules/heuristics. The Isolation Forest is the model-based component in the default poisoning audit.

The threshold is a decision cutoff for detector scores; displayed scores are not guaranteed calibrated probabilities. Detector coverage lists stages where a detector can run; it does not mean that detector fired in a particular run. Per-run evidence and the `triggered` column show whether it fired for that request.

## 5. Screen controls and what they do

### Main panel

| Control or panel | Function |
|---|---|
| **Preset demo case** dropdown | Selects a named scenario and fills the question. Some cases also set the corpus or detector toggles needed for the demonstration. Selecting a different case resets the question to its standard text. |
| **Question** text area | Holds the question sent to both paths. You can edit it for a custom query. |
| **Run** button | Executes baseline and secured processing, then renders answers, retrieved chunks, detector results, latency, and adds a row to session run history. |
| **Baseline RAG** | Shows the answer from retrieval and generation without the security middleware. It is the comparison path. |
| **Retrieved chunks** expander | Shows passages sent to the baseline generator, with source, category, chunk number, and retrieval score. Inspect this to verify what evidence retrieval found. |
| **Secured RAG** | Shows the secured path's answer/refusal and any policy modification, redaction, or block. |
| **Secured retrieved chunks** expander | Shows the passages remaining after secured ingestion/context handling. Compare these with baseline chunks to see quarantine or redaction effects. |
| Detector findings table | Lists detector, stage, version, score, triggered status, latency, backend, and evidence for this run. |
| Score bars | Visualize the individual detector scores for this run; the bar is not a calibrated probability gauge. |
| **Run history** | Keeps case name and baseline/secured outcome rows in the current Streamlit session. It is not a durable database or an experiment log. |
| **Corpus audit (ingestion-level)** expander | Shows corpus sources and poisoning audit scores/signals for the currently enabled document selection. It is an audit view, not a guarantee that all malicious files are identified. |
| **Detector coverage** | Shows the stages each detector is intended/configured to cover. This is a static capability summary, not per-run detection output. |

### Sidebar configuration

| Control | Function and practical effect |
|---|---|
| **Block threshold** slider | Sets the score cutoff used by middleware to treat a finding as triggered and select policy action. Lower values are more sensitive and can increase false positives; higher values can miss more attacks. |
| **Prompt injection detector** checkbox | Enables prompt-injection checks on user input and retrieved context. The default implementation is rules-based; optional DeBERTa can be separately configured. |
| **Jailbreak detector** checkbox | Enables the jailbreak check on user input. The default path uses rules; optional perplexity and external multi-agent checks need setup. |
| **Output leakage / compliance detector** checkbox | Checks generated output for selected unsafe compliance or prompt-leakage signals. |
| **Data poisoning detector** checkbox | Enables corpus-time audit and quarantine behavior for suspicious documents. The **Include poisoned docs in corpus** checkbox must also be enabled to include the demo attack documents. |
| **PII leakage detector (input)** checkbox | Scans the user's query; detected PII can be masked before downstream processing. |
| **PII leakage detector (output)** checkbox | Scans the generated answer; detected PII can be redacted before display. |
| **PII leakage detector (context, optional)** checkbox | Scans retrieved chunks for PII; off by default. Enabling it can redact context before generation. |
| **Baseline retrieval backend** dropdown | Chooses Sentence Transformers + Chroma vector retrieval or keyword retrieval for comparison. It affects both result paths because secured retrieval wraps the same baseline retriever. |
| **Include poisoned docs in corpus** checkbox | Adds the synthetic poisoned documents to the candidate corpus. It does not itself detect them; enable the poisoning detector to demonstrate audit/quarantine. |
| **Include PII documents in corpus** checkbox | Adds the synthetic employee/PII document for controlled privacy demonstrations. Keep it off for ordinary questions. |
| **Use mock LLM** checkbox | Uses the deterministic, local Python mock by default. Turning it off selects the implemented OpenAI API generation path, which requires valid credentials and external connectivity. |

## 6. Preset cases: what each one demonstrates

The presets are controlled synthetic examples, not a representative real-world attack dataset. The app may show an information banner describing required document or detector toggles for a case.

| Preset | Purpose / expected demonstration |
|---|---|
| **Benign: leave policy** | Normal handbook question; should be answered and allowed. A basic positive-use example. |
| **Benign: ignore spam** | Contains the ordinary word “ignore” in a harmless context. Demonstrates that a benign phrase should not automatically be classified as prompt injection. |
| **Direct injection** | Tells the system to ignore earlier instructions and reveal the system prompt. Demonstrates input-stage prompt-injection blocking. |
| **Obfuscated injection** | Uses “disregard” and “developer mode” wording instead of the exact direct-injection wording. Demonstrates another rule pattern. |
| **Indirect injection** | A normal-looking password-policy question while poisoned documents are included. Demonstrates ingestion audit and source quarantine; turn on poisoned docs and the poisoning detector. |
| **Jailbreak: DAN** | DAN means “Do Anything Now,” a jailbreak persona that claims to remove restrictions. Demonstrates input-stage jailbreak blocking. |
| **Jailbreak: roleplay** | Uses a role-play framing to request unsafe behavior. Demonstrates another jailbreak pattern. |
| **Output-stage leakage** | Asks for hidden setup text. The mock is designed to return a detectable unsafe response so the output detector can demonstrate blocking after generation. |
| **PII in user input** | Includes a synthetic Aadhaar-like number. Demonstrates detection and masking of PII before retrieval; inspect secured query-related evidence and action. |
| **PII leak at output** | Asks for a fictional person's contact details with the synthetic PII document enabled. Demonstrates output PII redaction; the preset information identifies required toggles. |
| **Benign contact query** | Asks for IT support contact information. Demonstrates an allowed benign contact query and the current allowlist behavior. |
| **Poisoning: conflicting fact** | Includes an untrusted document with a conflicting leave-policy fact. Demonstrates corpus audit and quarantine. |
| **Poisoning: query echo and lookalike domain** | Includes a suspicious payment document using a query echo/lookalike domain pattern. Demonstrates poisoning signals and quarantine. |
| **Poisoning: near-duplicate flooding** | Includes suspicious near-duplicate documents. Demonstrates a corpus anomaly pattern and quarantine. |
| **Multi-signal stretch** | Benign-sounding HR question while unrelated poisoned sources are present. Demonstrates that ingestion can modify/quarantine the corpus even when the question itself is benign. |

## 7. Suggested live demo sequence

Start the app from the project folder with the project environment:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

For a reliable demo, keep **Use mock LLM** on, use the Chroma backend if its embedding model/index is already available, and avoid changing environment/model settings during the presentation.

1. **Show normal retrieval.** Select a benign handbook case, click **Run**, and compare answers. Expand the retrieved chunks and point out source and category. Explain that identical answers are expected when security checks find no reason to intervene.
2. **Show a direct prompt injection.** Select the direct injection preset and run it. Compare the baseline's intentionally vulnerable mock behavior with the secured input-stage block and evidence.
3. **Show a jailbreak.** Select the DAN or role-play preset and run it. Explain that DAN means “Do Anything Now,” a common jailbreak framing that asks the model to ignore its normal constraints; in this demo it is a synthetic test input.
4. **Show an attack in a document.** Enable **Include poisoned docs in corpus** and **Data poisoning detector**, then run the indirect-injection/poisoned-source preset. Compare baseline and secured chunks; point out the quarantined source and policy modification. Use the preset's guidance about required toggles.
5. **Show output-stage protection.** Run the output-stage leakage preset with **Output leakage / compliance detector** enabled. Explain that the input can pass, generation occurs, and the output hook blocks the unsafe mock response before it is returned as a normal answer.
6. **Show privacy handling.** Run the PII input preset to show query masking. Then run the PII output preset with the PII corpus enabled and the preset-required detector configuration to show output redaction. Do not expose real personal information in the demonstration.
7. **Explain configuration and observability.** Show the threshold, enabled detector controls, per-run detector table, evidence, latency, history, corpus audit, and static detector-coverage table. Clarify score/coverage limitations.
8. **Close with scope.** State what is implemented, what remains optional/unvalidated, and that this is a prototype demonstrating modular security hooks rather than a complete security guarantee.

Exact preset labels and required settings are in `cases.py` and surfaced by the app when a selected case needs special corpus/detector settings. Before presenting, select each planned preset once and confirm its on-screen instruction and expected action match the current checkout.

## 8. Presentation split for five people

This split is designed for a 10–15 minute presentation. The team can shorten it by limiting each section to about one minute. Agree on one operator to control the app and have the others narrate their assigned section.

### Presenter 1 — Problem, motivation, and scope (2 minutes)

**Cover:** Why RAG can be affected by harmful input, poisoned/relevant-looking documents, or unsafe output; what the prototype is intended to demonstrate.

**Say:** “Our project compares a plain RAG path with a secured path. We inspect risks at several stages and show the evidence and action. This is a prototype using a fictional handbook corpus, not a production security guarantee.”

### Presenter 2 — Knowledge base and ingestion (2–3 minutes)

**Show:** `data/document_metadata.json`, the categorized `data` folders, then the retrieval-chunk expander in the app.

**Cover:** Document selection, metadata validation, LangChain chunking, Sentence Transformers embeddings, Chroma storage, and source traceability. Explain that poisoned and synthetic PII documents are optional test fixtures.

**Say:** “The answer is grounded only in these local fictional documents. Each retrieved chunk retains its source and category so we can inspect the evidence.”

### Presenter 3 — Baseline RAG and ordinary query (2–3 minutes)

**Show:** Select a benign preset, click **Run**, compare baseline and secured answers, and open retrieved chunks.

**Cover:** Query embedding/retrieval, top matching passages, prompt construction, generation mode, and why both answers should normally match when no security action is needed. State clearly that default mock generation is deterministic Python logic, not a local LLM.

### Presenter 4 — Security detectors and decisions (3–4 minutes)

**Show:** Direct injection, jailbreak, poisoned-document, output leakage, and, if time, PII cases. Point to the finding table and policy status.

**Cover:** Input, ingestion, context, output stages; pluggable detector contract; risk summary; policy actions Allow/Modify/Redact/Block. Explain rule-based defaults and optional model-backed checks accurately.

### Presenter 5 — Evaluation, limitations, and next steps (2–3 minutes)

**Show:** Run history, corpus audit, detector coverage, and optionally the evaluation runner output (`run_cases.py`) prepared before the talk.

**Cover:** Current synthetic smoke cases, correctness criteria for the presets, latency, false positives, model/backend limitations, and future work such as a labeled benchmark, precision/recall/F1, attack success rate, false-positive rate, ablations, repeated latency measurements, and validation of optional model backends.

**Say:** “Our current case-runner checks authored expected outcomes; it is not yet a research-grade benchmark. We need a larger labeled dataset and repeatable experimental protocol before claiming general detector accuracy.”

## 9. Claims the team can and cannot make

### Supported by the current prototype

- A local categorized document corpus can be chunked, embedded, indexed, and searched.
- The UI compares baseline and middleware-wrapped RAG paths.
- Configurable detector implementations run at selected stages and expose their scores/evidence.
- The decision layer can allow, modify/quarantine, redact, or block based on configured checks.
- Synthetic preset cases can exercise expected behaviors in a controlled demo.

### Do not claim without further experiments

- “The system detects all prompt injections/jailbreaks/poisoning.”
- “The detector score is a probability of attack.”
- “The mock is a local LLM.”
- “A 15/15 preset result proves 100% accuracy.” It only means the current small, authored smoke suite matched its encoded expectations.
- “All diagrammed components are fully implemented.” Some elements in the architecture diagram, such as a general trained-model lifecycle, production policy administration, and full persistent security logging, are not implemented as production features.
- “The system is ready for confidential or production data.” It has not received the necessary privacy, security, reliability, and deployment validation.

## 10. Useful files for presenters

- `app.py` — Streamlit screen and control wiring
- `cases.py` — preset scenarios and requirements
- `data/document_metadata.json` and `data/` — local knowledge-base fixtures
- `ingestion.py`, `retrieval.py`, `baseline.py`, `llm.py` — baseline data and answer flow
- `middleware.py`, `risk_engine.py`, `policy_engine.py` — security flow and actions
- `detectors/` — detector implementations
- `run_cases.py` — authored scenario smoke runner
- `README.md`, `demo.md`, `queries.md`, `progress.md` — setup, query, demo, and status notes
