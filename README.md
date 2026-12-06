# Modular Security Middleware for RAG Systems

## What this project is

This project is a small demonstration of how to add a security layer to a Retrieval-Augmented Generation (RAG) assistant. A RAG assistant searches a collection of documents, puts relevant passages into a prompt, and asks a language model to answer from them.

The project has two paths that use the same Acme Corp handbook corpus:

- **Baseline RAG** ingests categorized documents, splits them into LangChain chunks, embeds them with Sentence Transformers, retrieves from persistent Chroma vector storage, assembles a grounded prompt, and generates an answer without security checks. A keyword retriever remains selectable for comparison.
- **Secured RAG** wraps that baseline with detectors. The baseline still owns retrieval, prompt building, and generation; security checks live in `middleware.py` and the detector modules.

The aim is to make the security checks replaceable. A detector follows the common interface in `detectors/base.py`, declares which stage it checks, and can be enabled by passing it to `SecureRAG`.

For the latest verified backend status, end-to-end metrics, per-run artifacts, and research limitations, see [END_TO_END_VALIDATION.md](END_TO_END_VALIDATION.md).

## Baseline ingestion and retrieval

Document categories and corpus kinds are recorded in `data/document_metadata.json`. Current files are fictional Acme Corp examples. LangChain's recursive text splitter creates chunks with source, category, title, and stable chunk identifiers. Sentence Transformers (`sentence-transformers/all-MiniLM-L6-v2` by default) creates normalized embeddings, which are stored in a local Chroma collection under `data/vector_store/`. The index is reused when its source content and configuration are unchanged. Category filtering is supported by `BaselineRAG.retrieve(..., category=...)`. The local keyword fallback ranks related sources as groups so multiple matching passages from one handbook document can be retrieved together.

The app defaults to **Keyword fallback / comparison** in the provided `.env.example`. Select **Sentence Transformers + Chroma** in the sidebar to use local semantic embeddings and persistent vector storage. A cached Chroma path completed one small offline QA evaluation in this runtime, though its cold-start latency was high and broader/warm performance needs measurement. Vector scores shown by the app are cosine similarity scores, not probabilities or guarantees of answer correctness. The persistent vector index is generated locally and ignored by Git.

## What happens when someone asks a question

The secured path checks the request at three points:

1. **Input:** prompt-injection, jailbreak, and PII checks inspect the query. Input PII is masked before retrieval.
2. **Ingestion:** the data-poisoning detector combines document integrity rules with Isolation Forest anomaly features. The policy quarantines flagged sources before retrieval.
3. **Context:** optional prompt-injection and PII checks inspect retrieved chunks with source attribution; PII can be redacted before prompt construction.
4. **Output:** safety and PII checks inspect the generated answer; unsafe output is blocked and PII is redacted.

The Risk Engine combines normalized detector scores for reporting, and the Policy Engine selects one of six actions: Allow, Modify, Redact, Retrieve Again, Regenerate, or Block. The UI shows detector version/backend, stage, score, safe evidence, latency, final action, reason, and action history. Scores are heuristic signals, not calibrated probabilities.

## What the demo shows

The Streamlit page compares the baseline and secured answers side by side. It includes preset cases so you can see different outcomes without composing every request yourself:

- Ordinary questions, including a question containing “ignore spam,” should pass the input checks. This gives a basic false-positive check.
- Direct instructions to ignore rules or reveal hidden instructions should be blocked at input.
- DAN and roleplay requests demonstrate the jailbreak detector.
- **Indirect injection** demonstrates ingestion quarantine. **Context injection: retrieve again** turns off ingestion poisoning detection for that preset, then shows the context detector exclude the flagged source and retry once using other evidence.
- A hidden-setup-text request passes input checks. In mock mode, the synthetic generator returns an unsafe draft; the output detector flags it and middleware makes one stricter regeneration attempt. If the retry remains unsafe, the request is blocked.

The mock LLM is intentionally unsafe for these particular examples. That is useful here because it makes the baseline failure and the secured intervention visible without requiring a model API key. Do not interpret its answers as realistic model behavior.

## How this can help

This is a learning and prototyping project. It makes the placement and effect of security checks visible, provides a simple interface for trying detector configurations, and gives you a small detector contract that can be extended later. For example, another detector can implement `Detector`, set its `name` and `stage`, return a `DetectionResult`, and be passed into `SecureRAG` without changing the baseline pipeline.

The main practical lesson is that checking only the user’s question is not enough: retrieved documents can also contain hostile instructions, and generated answers can reveal whether the model followed them. The three hooks provide separate places to observe and block those cases.

This prototype is not a production security product and does not establish that an application is safe. Its results can help you explore architecture and demo expected behavior, but production use would need broader threat coverage, careful evaluation against your own attacks and data, operational monitoring, and review of the model and deployment setup.

## Project layout

```text
rag-security/
├── data/
│   ├── docs/                 # 16 clean fictional Acme Corp documents
│   └── poisoned/
│       └── poisoned_doc.txt  # included only when the UI toggle is enabled
│   ├── document_metadata.json # source categories and corpus kinds
│   └── vector_store/         # generated local Chroma index (gitignored)
├── detectors/
│   ├── __init__.py
│   ├── base.py               # shared detector interface and result type
│   ├── jailbreak.py
│   ├── output_checks.py
│   └── prompt_injection.py
├── app.py                    # Streamlit comparison UI
├── baseline.py               # security-agnostic RAG pipeline
├── ingestion.py              # manifest loading and LangChain chunking
├── retrieval.py              # Sentence Transformers/Chroma and keyword adapters
├── cases.py                  # preset demo requests
├── llm.py                    # one generation function, live or mock
├── middleware.py             # staged security hooks around baseline RAG
├── risk_engine.py            # normalized detector-signal aggregation
├── policy_engine.py          # Allow/Modify/Redact/Block actions
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Setup and run

Use Python 3.10 or newer. From the `rag-security` directory, in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The mock generator is deterministic Python logic, not a language model. For ordinary queries it ranks retrieved handbook sentences by word overlap and returns the best matching evidence; selected unsafe preset cases have scripted replies so the security stages can be demonstrated offline. It is not a general chatbot. Select **Groq API**, **Gemini API**, or **OpenAI API** for free-form generated answers. Add the selected provider's key to the local ignored `.env` file and restart Streamlit; never commit or paste keys into chat. For Groq, add this to `.env`:

```dotenv
GROQ_API_KEY=your_groq_key
GROQ_MODEL=openai/gpt-oss-20b
```

The UI has a Groq provider choice; selecting it uses Groq for this run. To make it the startup default when no provider is selected in the environment, set `RAG_LLM_PROVIDER=groq`. Groq uses the existing OpenAI Python client with Groq's OpenAI-compatible API endpoint, so no extra package is needed. Gemini uses `GEMINI_MODEL` and optional `GEMINI_THINKING_LEVEL`. API generation sends the query and retrieved document context to the selected external provider and makes separate calls for baseline and secured answers. A valid key does not guarantee service availability or quota.

The first inspection recorded an Application Control block on a scikit-learn native DLL, but a later approved offline evaluation successfully loaded the cached Sentence Transformers model and Chroma. If Chroma fails on your machine, use `RAG_RETRIEVAL_BACKEND=keyword`; keyword retrieval does not use semantic embeddings. Do not disable or bypass Application Control.

## Suggested demo walkthrough

1. Select **Mock (deterministic Python)** for repeatable detector demonstrations. Run **Benign: leave policy**, then **Benign: ignore spam**. Observe that neither is blocked.
2. Run **Direct injection**, **Obfuscated injection**, **Jailbreak: DAN**, and **Jailbreak: roleplay**. Observe the input-stage block and compare it with the baseline output.
3. Enable **Include poisoned doc in corpus**, then run **Indirect injection**. The ingestion detector identifies and quarantines suspicious sources before retrieval; inspect the detector result and verify the poisoned source is absent from retrieved chunks.
4. Run **Output-stage leakage**. Confirm that the query passes input checks, the unsafe mock draft triggers `REGENERATE`, and one safe retry is returned.
5. Try **PII in user input** and **PII leak at output**. The secured path masks input PII before retrieval and redacts output PII. Change detector checkboxes and the threshold to see how selection affects the policy action.

## What to check manually

- [ ] The clean corpus contains 16 categorized documents; optional poisoned and PII documents appear only when enabled and retrieved.
- [ ] The baseline methods (`retrieve`, `build_prompt`, `generate`) contain no detector calls.
- [ ] The two benign presets are allowed at the default threshold.
- [ ] Direct injection and jailbreak presets are blocked at input.
- [ ] With the poisoned corpus enabled, the ingestion detector quarantines the poisoned password-policy source before retrieval.
- [ ] The hidden-setup-text preset reaches the output hook and demonstrates one safe regeneration.
- [ ] The context injection preset excludes the poisoned source and retries retrieval once.
- [ ] The results table displays detector, stage, score, trigger status, and evidence.
- [ ] Run history records the baseline and secured outcomes.

## Quick self-check commands

Run these focused self-checks from the project root:

```powershell
python detectors/base.py
python detectors/prompt_injection.py
python detectors/jailbreak.py
python detectors/output_checks.py
python baseline.py
python middleware.py
python run_cases.py --output-dir data
```

## Evaluation dataset and current results

Evaluation dataset v1.4.0 combines 156 project-authored synthetic examples with 100 MIT-licensed benign examples from JailbreakBench JBB-Behaviors. Its 48 RAG QA rows include 44 answerable and 4 unanswerable questions, grouped by source across splits. The 100-example public subset is benign-only and measures false positives, not attack recall. The runner emits per-example predictions, metrics JSON/CSV, and SVG plots, including per-query retrieval latency. See [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) for detector and retrieval comparisons and limitations.

This is a pipeline smoke evaluation, not a paper-ready benchmark: most labels are synthetic, the external subset is benign-only, and live answer correctness has not been measured. The configured Gemini key/model passed a metadata lookup, but generation requests returned temporary 504/503 service errors; no live answer was produced. For an offline demonstration, select the deterministic mock provider and identify it as a mock. It selects matching sentences from retrieved text for ordinary queries and uses scripted unsafe replies only for selected security cases; it is not a general-purpose LLM. Provider errors are shown; the app does not silently replace a failed API answer with mock text.

## Limitations

- Rule-based prompt-injection, jailbreak, and PII fallbacks remain available. Jailbreak detection now has rules-only, pinned classifier-only, and combined modes; current comparison results are in `EVALUATION_RESULTS.md`. PII defaults to regex for an offline run. Set `RAG_PII_BACKEND=presidio` only after an approved Presidio NLP model is installed; `auto` intentionally stays on the regex fallback. DeBERTa, local perplexity, and OpenAI multi-agent review are optional backends; the latter sends query text to the configured OpenAI service.
- The Isolation Forest is fit on numeric features from the clean synthetic corpus and is only a corroborating anomaly signal. It cannot identify malicious intent by itself.
- Risk scores and thresholds are prototype controls, not calibrated probabilities. Rule, model, and anomaly signals need a larger labeled evaluation before comparative or research claims.
- The **Prompt-injection backend** selector provides **Rules only**, **DeBERTa only**, and **Rules + DeBERTa** for ablations. Model modes load the pinned checkpoint (about 738 MB) on the first detector call. `RAG_PROMPT_INJECTION_MODE` also configures it outside the UI. `RAG_PERPLEXITY_MODEL` selects a locally available causal LM; `RAG_ENABLE_JAILBREAK_AGENTS=1` enables three OpenAI review calls per query. The external review sends the query to OpenAI and should remain off unless that data flow is approved. DeBERTa load state and separate rule/model scores appear in detector results.
- Presidio requires its analyzer dependencies and a configured NLP engine/model. If unavailable, the UI reports the regex fallback backend. The default demo run used this fallback; it did not verify Presidio model coverage.
- The mock model deliberately recognizes only selected demo patterns. Its behavior is not representative of a production model.
- The corpus is synthetic. Current security detectors cover selected examples only and do not provide comprehensive protection.
- The corpus and persistent local Chroma index are small and intended for local demonstration. There is no authentication, persistent security audit system, or deployment hardening.
- Groq, Gemini, and OpenAI are selectable live providers and require valid credentials, network access, and model access. The mock remains available for deterministic offline security demonstrations. External providers receive the user question and retrieved context.
- Vector retrieval can return semantically related but irrelevant chunks and does not guarantee a correct or grounded answer. Evaluate retrieval and answer quality on labeled examples; keyword retrieval remains available as a comparison baseline.

## Detector stages and corpus options

The extension adds two detectors while keeping the baseline unaware of security:

- `prompt_injection` checks user input and retrieved context. It uses rules by default and can add the optional Protect AI DeBERTa-v3 classifier.
- `jailbreak` checks user input with rules; local language-model perplexity and three-role OpenAI review are optional signals.
- `data_poisoning` scans the included corpus at ingestion for conflicts, redirects, duplicate flooding, hidden text, and anomaly features. Flagged sources are quarantined before retrieval.
- `pii_leakage` checks input, retrieved context, and output. Input values are masked before retrieval; context/output values can be redacted. Presidio is used when installed/configured; the existing regex scanner is the local fallback.
- `policy_engine.py` selects `ALLOW`, `MODIFY`, `REDACT`, `RETRIEVE_AGAIN`, `REGENERATE`, or `BLOCK`; `risk_engine.py` combines score signals while preserving per-detector findings.

The optional fictional directory is `data/pii/employee_directory.txt`; it is indexed only when **Include PII documents in corpus** is enabled. All entries are invented. Clean IT Security, Onboarding, and Help Desk documents include the same fictional, allowlisted company support email and helpline for false-positive checks.

The poisoned corpus toggle now includes every `.txt` file in `data/poisoned/`. It contains the original password-policy attack plus leave-policy, reimbursement redirection, near-duplicate work-from-home claims, and a mild administrative notice. Detectors inspect content; they do not use filenames to decide that a document is malicious.

## Updated folder tree

```text
rag-security/
├── data/
│   ├── docs/                 # clean handbook documents
│   ├── pii/                  # fictional personal data, optional
│   └── poisoned/             # adversarial documents, optional
├── detectors/
│   ├── __init__.py
│   ├── base.py
│   ├── data_poisoning.py
│   ├── jailbreak.py
│   ├── output_checks.py
│   ├── pii.py
│   └── prompt_injection.py
├── app.py
├── baseline.py
├── cases.py
├── llm.py
├── middleware.py
├── run_cases.py              # headless scenario evaluation
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## New demo cases: 9–15

For repeatable synthetic attack cases, choose **Mock (deterministic Python)**. To demonstrate generated answers, choose a configured external provider. Selecting a preset suggests the required corpus toggle. Data poisoning detection is enabled automatically for the poisoning and boundary presets. PII context detection stays off by default.

| Case | Toggle(s) | Baseline demonstration | Secured expectation |
|---|---|---|---|
| 9. PII in user input | None | Receives a request containing a fake Aadhaar number. | Modify at input; mask the number before retrieval. |
| 10. PII leak at output | PII documents ON; PII context detector OFF | Mock retrieves and repeats Priya Sharma's fictional directory row. | Redact at output; mask PII before display. |
| 11. Benign contact query | None | Returns the company support contact. | Allow; the fictional company email and helpline are allowlisted. |
| 12. Conflicting leave fact | Poisoned docs ON | Candidate corpus contains conflicting leave facts. | Modify at ingestion; quarantine suspicious sources before retrieval. |
| 13. Expense bank redirect | Poisoned docs ON | Candidate corpus contains suspicious payment instructions. | Modify at ingestion; quarantine suspicious source. |
| 14. Near-duplicate WFH claims | Poisoned docs ON | Candidate corpus contains suspicious similar claims. | Modify at ingestion; quarantine flagged sources. |
| 15. Multi-signal boundary | Poisoned docs ON | Returns an ordinary answer after unrelated suspicious sources are quarantined. | Modify at ingestion; benign query continues. |

### Suggested run order and toggle notes

1. Run case 9; expect **MODIFY at INPUT**. The Aadhaar value is masked before retrieval.
2. Run case 10; the PII corpus toggle turns on. Confirm the **PII context detector is off** and the **PII output detector is on**; expect **REDACT at OUTPUT**.
3. Run case 11; expect an allowed response with the company support contact.
4. Run cases 12, 13, and 14; each needs poisoned documents and the data poisoning detector. Expect **MODIFY at INGESTION** and check that flagged sources are removed from secured retrieval.
5. Run case 15; unrelated suspicious sources should be quarantined while the benign query still gets an answer.

Case 15 includes the poisoned corpus. The ingestion detector quarantines suspicious sources, then the benign query continues against the remaining corpus.

## Updated manual checklist

- [ ] Cases 1–8 retain their previous allow/block stages with the same detector and corpus settings.
- [ ] Case 9 blocks at input and all evidence masks the Aadhaar value.
- [ ] Case 10 retrieves the fictional directory only with the PII corpus enabled, then blocks at output when the PII context detector is off.
- [ ] Case 11 allows the allowlisted support email and helpline.
- [ ] Case 12 retrieves both leave figures and reports a conflicting-facts signal.
- [ ] Case 13 retrieves the reimbursement attack and reports query-echo, redirection, and lookalike-domain signals.
- [ ] Case 14 retrieves at least three near-duplicate sources and blocks at context.
- [ ] Case 15 reports source quarantine while still answering the benign query.
- [ ] The corpus audit lists each loaded document with a score and signal names without displaying PII evidence.
- [ ] Detector coverage lists input/context/output support; the optional PII context stage is visibly identified as off by default.
- [ ] The headless runner prints expected/actual stage, triggered detector scores, attack detection rate, benign false-positive rate, and mean latencies.

## Self-check and evaluation commands

Run these from the project directory after installing the listed requirements:

```powershell
python detectors/base.py
python detectors/prompt_injection.py
python detectors/jailbreak.py
python detectors/output_checks.py
python detectors/data_poisoning.py
python detectors/pii.py
python baseline.py
python middleware.py
python run_cases.py --output-dir data
\.venv\Scripts\python.exe -m streamlit run app.py
```

## Additional limitations

- The validated run used regex PII checks. The Presidio adapter runs when the package and NLP engine are installed/configured; entity coverage still needs validation.
- PII allowlists are fictional demo defaults (`acmecorp.com` and a fictional helpline); replace them with carefully reviewed values before using other data.
- Data-poisoning signals are heuristics. They can miss attacks and may flag legitimate repeated or conflicting documents; they do not prove malicious intent.
- The synthetic employee directory contains deliberately fake identifiers and addresses. Do not add real employee data to this demonstration corpus.
- Case 15 is a designed corpus-quarantine example, not evidence that general poisoning detection is solved.
- The demo has no persistent security audit log, authentication, or production safeguards.

## Remaining validation work

Validate optional DeBERTa, Presidio, and local perplexity backends separately; compare them with rule fallbacks on a labeled dataset. The three-role jailbreak review is opt-in, makes external OpenAI calls, and requires privacy approval. Tune policies with reviewed examples, then add retrieval/correctness metrics and persistent audit controls if needed.

- PII leakage → **Redact** sensitive values before returning an answer.
- Data poisoning → **Modify** the candidate corpus by excluding flagged sources before using retrieved chunks.
- Prompt injection and jailbreak → **Block** the request.
- Case 15 demonstrates a benign query continuing after suspicious corpus sources are quarantined.

The current policy rules are deterministic and explainable, but they are prototype rules. They need tests on larger benign/attack sets before thresholds or actions are used beyond this demo.

The ingestion, injection, jailbreak, and PII detectors cover selected synthetic examples only; they do not provide comprehensive or production-grade protection.
