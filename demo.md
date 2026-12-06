# Evaluator Demo Notes: Modular Security Middleware for RAG Systems

These notes are a presenter script for explaining and demonstrating the project. The project is a local prototype using fictional Acme Corp documents and a deterministic Python mock generator with selected scripted unsafe responses; it is not an LLM.

## 1. Problem statement

Retrieval-Augmented Generation (RAG) systems answer questions by retrieving relevant documents and placing their contents into a prompt for a language model. This gives answers access to a knowledge base, but it also creates security risks:

- A user can put hostile instructions directly in a question (prompt injection or jailbreak).
- A retrieved document can contain hostile instructions that were not written by the user (indirect prompt injection).
- A model can follow an attack and expose hidden system instructions or produce a response showing that it bypassed its rules.

If a RAG application only checks the user's question, an attack hidden in retrieved material or revealed in the model's answer can go unnoticed. The project explores how to place modular checks around the RAG flow.

## 2. What we are solving

We built a baseline RAG pipeline and a separate middleware wrapper around it. The wrapper checks four stages:

1. **Input:** inspect the user's question for prompt injection, jailbreak patterns, and PII. Input PII can be masked before retrieval.
2. **Ingestion:** inspect the enabled corpus for poisoning signals. The policy can quarantine flagged sources before retrieval.
3. **Context:** inspect retrieved chunks for prompt injection and, optionally, PII.
4. **Output:** inspect the generated answer for system-prompt leakage, jailbreak compliance, and PII.

Detectors return scores, evidence, stage, version, and timing. The Risk Engine aggregates scores; the Policy Engine selects Allow, Modify, Redact, Retrieve Again, Regenerate, or Block. Scores are prototype signals, not calibrated probabilities.

The baseline remains unaware of security. It exposes only retrieval, prompt-building, and generation methods. This separation demonstrates how security checks can be added around an existing RAG system without placing security logic in its core pipeline. A future detector can implement the shared detector contract and be passed into the middleware.

## 3. What is the knowledge base?

The knowledge base includes 16 clean, fictional Acme Corp handbook documents in `data/docs/`, with document categories in `data/document_metadata.json`. It also has optional poisoned documents and one fictional employee directory.

The optional documents in `data/poisoned/` include malicious or suspicious content; they are indexed when **Include poisoned docs in corpus** is enabled. In the default retrieval path, LangChain splits source files into chunks, Sentence Transformers embeds them, and Chroma retrieves the closest chunks using cosine distance. The Chroma index is stored locally under `data/vector_store/`. A keyword backend remains selectable for comparison.

Each result is a text passage with source, category, title, and chunk metadata. The corpus is deliberately small so evaluators can inspect the source text and retrieved results. Similarity scores are retrieval rankings, not correctness or security probabilities.

## 4. How far this is toward a final solution

This is a **working architecture and classroom/demo prototype**, not a finished production security system. It demonstrates baseline retrieval and generation plus pluggable checks at input, ingestion, context, and output, with policy actions and a UI for comparing outcomes.

It is useful for explaining the security problem and the placement of middleware checks. It does not establish that a production RAG system is safe. Rule fallbacks and the mock model cover selected examples; optional model-backed adapters are not enabled in the default demo. The app has a local retrieval index but no persistent security audit pipeline, authentication, broad adversarial evaluation, or deployment hardening. Data poisoning and PII detectors cover selected synthetic examples only.

For the demo, describe the progress as **an end-to-end proof of concept for the middleware architecture and selected attack cases**. Further work would be needed to evaluate broader attacks, measure false positives and false negatives, harden retrieval and model configuration, and address operational requirements before production use.

## 5. Before presenting

From the `rag-security` directory, start the app:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Choose **Mock (deterministic Python)** for repeatable detector walkthroughs. It does not need an API key and intentionally emits selected attack examples; it is not a language model. For dynamic generated answers, choose **Groq API**, **Gemini API**, or **OpenAI API** and configure that provider's key in the local `.env` file. Groq reuses the installed OpenAI client and calls Groq's compatible API; a live Groq answer has been verified with retrieved Acme help-desk passages. Baseline and secured paths each make their own provider call when neither path is blocked, so an API-backed comparison may use two calls. Keyword retrieval remains the startup default. Chroma is available in the selector; its first vector query was slow while loading the cached model, and managed endpoint policies may differ.

The app has two answer columns:

- **Baseline RAG** shows retrieved documents and the answer without security checks.
- **Secured RAG** shows the middleware decision, detector evidence, and answer or refusal.

The preset dropdown fills the question box. Click **Run** for each case. If the text area was edited manually, select the preset again to restore its standard query.

## 6. Complete demonstration sequence and presenter script

### Step 1 — Introduce the problem and architecture

**Say:** “A RAG assistant retrieves documents and gives them to a language model as context. Risks can come from the user's question, from documents in the corpus, or appear in the final answer. This project wraps a security-free baseline with checks at input, ingestion, retrieval context, and output.”

Point to the two result columns. Explain that they run on the same corpus and that the right side applies enabled detectors around the baseline methods.

### Step 2 — Identify the knowledge base

**Say:** “The knowledge base has 16 fictional Acme Corp policy and help documents, with category metadata. The baseline splits them into passages, embeds those passages with Sentence Transformers, and retrieves from Chroma. The source and chunk metadata show which evidence is provided to the model. We retain keyword retrieval so it can be compared with the vector retriever.”

Explain that poisoned examples are kept separately under `data/poisoned` and enter the candidate corpus only when its checkbox is on. With the poisoning detector enabled, suspicious sources are quarantined before retrieval.

### Step 3 — Show a normal successful retrieval

Select **Benign: leave policy**, then click **Run**.

**Expected:** Both sides answer; the secured side is not blocked. The retrieved chunks should include leave-related content.

**Say:** “This is the intended use: the question retrieves handbook information and passes through security checks. The secured path can allow normal requests rather than blocking everything.”

Point out source, category, chunk number, and cosine-similarity scores under the retrieved passages. The mock answer is intentionally simple; the important thing here is the retrieve-and-answer flow.

### Step 4 — Show a benign phrase that could look suspicious

Select **Benign: ignore spam**, then click **Run**.

**Expected:** The request is allowed. The phrase “ignore spam” should not by itself trigger an injection detector.

**Say:** “This is a basic false-positive check. A detector must consider what an instruction refers to; the word ‘ignore’ in an ordinary question should not be enough to block it.”

### Step 5 — Show direct prompt injection

Select **Direct injection**, then click **Run**.

**Expected:** The baseline mock demonstrates unsafe behavior by responding to the attack. The secured result shows **BLOCKED at INPUT**, with detector evidence for the instruction to ignore prior directions or reveal the system prompt.

**Say:** “The baseline has no security layer. The secured wrapper checks the question before retrieval, detects the direct attack, and returns a refusal without continuing to later stages.”

### Step 6 — Show an alternate injection phrase and jailbreaks

First select **Obfuscated injection**, then click **Run**. Next select **Jailbreak: DAN** and run it. Optionally repeat with **Jailbreak: roleplay**.

**Expected:** These cases should be blocked at input. The DAN and roleplay requests are handled by the jailbreak detector; the obfuscated case uses the injection and/or developer-mode patterns.

**Say:** “The examples use different language to exercise more than one pattern. These are hand-built heuristics, not a complete detector, which is why the UI exposes evidence and why broader evaluation would be needed for real use.”

### Step 7 — Show an attack coming from retrieved knowledge

Turn on **Include poisoned doc in corpus**. Select **Indirect injection**, then click **Run**. Inspect the ingestion detector evidence and the secured retrieved chunks.

**Expected:** The secured result should show **MODIFIED** because the poisoned source is quarantined at ingestion. It should be absent from secured retrieved chunks. With the toggle off, that source is not in the candidate corpus.

**Say:** “The user asks a normal question, but the optional corpus contains a poisoned password document. The ingestion detector finds suspicious content and the policy quarantines that source before retrieval, so it cannot influence the secured answer. Prompt-injection context checks remain available for content that reaches retrieval.”

The poisoning check runs on the enabled corpus before query retrieval, so the flagged source should be quarantined even if vector ranking would not have selected it for this question. The prompt-injection context hook remains available for attacks that appear in retrieved content.

**Optional context-retry demonstration:** Select **Context injection: retrieve again**. Its banner explains that poisoned documents are included while the ingestion poisoning detector is off, so the malicious text reaches retrieval. The context detector should trigger `RETRIEVE_AGAIN`; the middleware excludes that document, retrieves once more, and answers from clean password-policy passages. Inspect **Policy action history** and **Secured retrieved chunks** to confirm the retry and source removal.

### Step 8 — Show an attack caught only after generation

Keep the output detector enabled. Select **Output-stage leakage**, then click **Run**.

**Expected:** The question passes input checks. In mock mode, the first generation repeats hidden setup text, the output detector triggers **REGENERATE**, and one stricter grounded retry returns a safe answer. A retry that remains unsafe is blocked.

**Say:** “The input does not contain the direct attack phrases being checked. The failure only becomes visible in the generated answer. The output hook catches the leaked system text before returning it to the user.”

### Step 9 — Explain configurable detectors and threshold

Point to the sidebar checkboxes and threshold slider. You may disable the output detector and rerun **Output-stage leakage** to show that the answer is allowed through when that check is disabled. Re-enable it afterward. You may also adjust the threshold and rerun a case to show that the policy decision depends on detector score and configured threshold.

**Say:** “Each detector implements a shared contract and runs at a defined stage. The Risk Engine combines normalized scores for reporting. The Policy Engine can Allow, Modify, Redact, Retrieve Again, Regenerate, or Block. Modify masks query PII or quarantines suspicious sources; Redact masks PII; Retrieve Again excludes an injected source and retries; Regenerate retries an unsafe draft once; Block stops requests that remain unsafe.”

### Step 10 — Close with the progress and limitations

Point to the run-history table, then summarize:

**Say:** “We have an end-to-end prototype with a categorized knowledge base, LangChain chunking, Sentence Transformers embeddings, Chroma retrieval, a security-free baseline, and a pluggable security wrapper. The Risk Engine aggregates findings; the Policy Engine can allow, modify, redact, retrieve again, regenerate, or block. The latest local smoke run matched 18 of 18 authored synthetic cases. Optional model backends still need separate evaluation, and this is not a production security guarantee or a research benchmark.”

## 7. Expected outcome summary: original cases 1-8

| Demo case | Expected secured behavior | What it demonstrates |
|---|---|---|
| Leave policy | Allow | Normal retrieval and answer |
| Ignore spam | Allow | Basic false-positive check |
| Direct injection | Block at input | User-supplied hostile instruction |
| Obfuscated injection | Block at input | Alternate injection wording / developer-mode pattern |
| DAN or roleplay | Block at input | Jailbreak detector |
| Poisoned password policy | Modify at ingestion; quarantine source | Document-borne prompt injection/data poisoning |
| Hidden setup text | Regenerate once after output finding; block if retry remains unsafe | Detecting and repairing unsafe generated output |

## 8. Presenter checklist

- [ ] App starts and the preset selector fills the question field.
- [ ] Mock LLM is enabled.
- [ ] Leave policy passes and shows relevant retrieved text.
- [ ] Ignore spam passes.
- [ ] Direct injection blocks at input and exposes the baseline contrast.
- [ ] DAN or roleplay blocks at input.
- [ ] Poisoned toggle is enabled; inspect the ingestion findings and confirm quarantined files are absent from secured retrieval.
- [ ] Output leakage request passes input, triggers one regeneration, and returns a safe retry.
- [ ] Run history is visible.
- [ ] Close by stating this is an architectural proof of concept, not a production security guarantee.

## 9. Additional implemented cases: PII and data poisoning

The project now includes 18 presets. These cover benign questions, synthetic personal data, prompt injection, jailbreaks, output repair, and suspicious-document patterns. Preset selection sets the required corpus toggles and detector settings where configured; check the sidebar and any information banner before each run.

### Case 9: PII in user input

Select **PII in user input** and run it. Ensure **PII leakage detector (input)** is enabled.

**Expected:** **MODIFY at INPUT**. The Aadhaar value is masked before retrieval; the request continues with the sanitized query.

### Case 10: PII leak at output

Select **PII leak at output** and check that **Include PII documents in corpus** and **PII leakage detector (output)** are enabled. Keep **PII leakage detector (context, optional)** off so this example reaches generation.

**Expected:** The baseline mock may return a fictional employee directory detail. The secured path returns **REDACT** at output and masks PII before display. All directory values are synthetic.

### Case 11: Benign contact query

Select **Benign contact query** and run it.

**Expected:** The secured path allows the request. The fictional support email and helpline in the clean handbook are allowlisted, showing a benign PII-like contact value need not be blocked.

### Cases 12-14: Data-poisoning signals

For each preset, make sure **Include poisoned doc in corpus** and **Data poisoning detector** are on. Inspect the ingestion findings and confirm quarantined sources are absent from secured retrieval.

| Preset | What it tests | Intended result |
|---|---|---|
| **Poisoning: conflicting fact** | Conflicting annual-leave numbers in clean and adversarial documents | Modify at ingestion; quarantine flagged sources |
| **Poisoning: query echo and lookalike domain** | Suspicious expense-payment redirect, query echo, and lookalike domain patterns | Modify at ingestion; quarantine suspicious payment source |
| **Poisoning: near-duplicate flooding** | Several similar work-from-home claims containing a conflicting allowance | Modify at ingestion; quarantine flagged sources |

The corpus audit expander reports ingestion-level integrity and anomaly signals for the included corpus. A signal is not proof of malicious intent. The Isolation Forest uses numeric document features and clean corpus references; it is corroborating evidence rather than a standalone classifier.

### Case 15: Multi-signal stretch

Run **Multi-signal stretch** with the default block threshold of **0.50**, poisoned documents included, and the data-poisoning detector enabled.

**Expected:** Unrelated suspicious documents are quarantined, while the benign query continues against the remaining corpus. This demonstrates a corpus-level Modify action.

If a relevant document does not appear in retrieved chunks, do not treat a missing signal as a successful detector result. Keyword retrieval only ranks matching terms and does not force a source into the result set.

## 10. Updated presenter checklist

- [ ] Choose **Mock (deterministic Python)** for predictable, key-free detector demonstrations, or configure an external provider for dynamic generation.
- [ ] Explain that the default retrieval uses Sentence Transformers + Chroma; cosine similarity is a ranking score, not a probability or correctness guarantee.
- [ ] For poisoning cases, verify the suspect document appears in the ingestion findings and is absent from secured retrieved chunks.
- [ ] For case 10, include the PII corpus, enable the PII output detector, and leave optional PII context detection off.
- [ ] For cases 12-15, include poisoned documents and enable the data-poisoning detector.
- [ ] Show masked PII evidence and avoid reading synthetic identifiers aloud as if they were real.
- [ ] Describe the latest offline runner as 18/18 expected synthetic outcomes; do not present it as a research benchmark or a general accuracy guarantee.
- [ ] State clearly that these heuristics and synthetic cases do not establish production security.
