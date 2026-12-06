# Phase 1 Report: Dynamic RAG Generation Providers

**Implementation status:** Gemini and OpenAI adapters are implemented; a Groq adapter is now added through Groq's OpenAI-compatible API. Groq request construction has only been locally checked with a fake response; live Groq generation awaits the user's Groq API key. The configured Gemini key/model passed metadata lookup, but live generation remains unverified.  
**Phase gate:** Partially passed; the provider adapter is installed and locally exercised. The latest request using `gemini-2.5-flash` returned `404 NOT_FOUND` because Google limits 2.5 model access for new projects. Google’s current model guide recommends Gemini 3.8 Flash for new projects. The current live response for 3.8 is not confirmed.

## Latest live check (2026-11-15)

The configured key successfully completed a metadata-only model lookup, which returned `models/gemini-3.8-flash` / “Gemini 3.8 Flash.” Generation calls returned HTTP 504 `DEADLINE_EXCEEDED` and HTTP 503 `UNAVAILABLE`; the most recent live answer attempt on 2026-11-15 again returned 504. This confirms model metadata access, but no generated answer has been verified. No mock fallback was used for the Gemini requests. The key value was never printed. No OpenAI API key is configured locally, so that alternative provider was not tested. Retest generation when the Google service is available or configure an approved alternative provider.

## What changed

- Added provider adapters for deterministic mock, Gemini API, and OpenAI API behind a shared provider-neutral generation entry point in `llm.py`.
- Added Groq as another explicit provider using the installed OpenAI Python client with `https://api.groq.com/openai/v1`; default model setting is `openai/gpt-oss-20b`, overridable with `GROQ_MODEL`. No Groq SDK or additional package install is required. The app prefers Groq when its key is configured, while the provider can also be selected directly.
- Kept the mock for reproducible preset demonstrations; UI labels it as deterministic Python, not as a language model.
- Added Gemini support through the official `google-genai` SDK, pinned as `google-genai==1.75.0` in `requirements.txt`. The configured model is `gemini-3.8-flash`; the model name can be changed with `GEMINI_MODEL`.
- Added provider selection in the Streamlit sidebar. If no provider is forced and a Gemini key is configured, the UI selects Gemini; otherwise it chooses an available configured API provider, or the mock when no key is available.
- Added clear missing-key handling. The Gemini SDK is imported only when Gemini is selected, so mock mode still starts without the SDK or a key.
- Added generation metadata: provider, model, prompt template version, temperature, output-token limit, timeout, provider token counts when supplied, and generation latency. No key or raw prompt is included in metadata.
- Unified the baseline and secured system prompt. Both paths now use the same generator provider, model, prompt template, and generation configuration, making the security middleware the intended comparison difference.
- Added source citation and abstention guidance to the system prompt for live providers. Citations are model-generated and still need evaluation for correctness.
- Changed the UI's unset retrieval-backend default to `keyword` for a low-dependency fallback. A later offline evaluation loaded cached Sentence Transformers + Chroma successfully; see `EVALUATION_RESULTS.md`. Keep keyword as the safe fallback if the target endpoint blocks native dependencies.
- Updated `.env.example`, README, demo instructions, and progress status. After the key was mistakenly placed in `.env.example`, it was moved into the ignored local `.env` without printing it; the template was cleared. Neither file's secret value was printed.

## Safe run setup

1. Get a Gemini API key from Google AI Studio. Keep it private; do not put it in source code or send it in chat.
2. Add this line to the ignored local `.env` file in the project directory:

   ```dotenv
   GEMINI_API_KEY=your_private_key_here
   ```

3. The local project is configured with `GEMINI_MODEL=gemini-3.8-flash`. Gemini 3 requests use low thinking by default (`GEMINI_THINKING_LEVEL=low`) to reduce latency. The app detects the key and defaults the provider selection to Gemini unless `RAG_LLM_PROVIDER` explicitly overrides it.
4. Restart Streamlit after editing `.env`.
5. Run from `D:\MajorSep\rag-security`:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```

6. The current environment uses keyword retrieval. The question and retrieved document context are sent to Gemini when selected. If both baseline and secured flows generate an answer, one Run makes two Gemini requests. A blocked secured flow may skip its Gemini call.

The API key authenticates the request; model availability, usage limits, and billing are controlled by the Google AI Studio account. Do not use confidential source documents with an external provider unless that data flow is approved.

## Verification performed

- Installed `google-genai==1.75.0` in the project `.venv` after the sandbox denied PyPI access and the package installation was approved through the environment's escalation prompt.
- `pip check`: passed, no broken requirements.
- Imported Gemini SDK and constructed `GenerateContentConfig` and timeout options: passed.
- In-memory syntax compilation of `app.py`, `baseline.py`, `llm.py`, and `middleware.py`: passed. `compileall` could not write `.pyc` files because the existing `__pycache__` directory is not writable; the in-memory compile avoided filesystem writes.
- Keyword + mock baseline smoke query: returned four chunks and a relevant help-desk answer.
- Secured prompt-injection smoke query: blocked at input, and correctly had no generation metadata because no generation call occurred.
- Gemini adapter was called against a local fake client (no network request); response text and fake token counts were recorded in `GenerationOutput`.
- Headless Streamlit server startup: passed at `http://localhost:8502`; server was stopped after startup verification.
- Rechecked after the latest UI update: Streamlit started at `http://localhost:8512`, and `/_stcore/health` returned `ok`; the server was stopped afterward.
- `run_cases.py` now explicitly sets mock generation, keyword retrieval, and regex PII, then writes aggregate JSON, case CSV, and a latency SVG. All 15 offline presets passed with the mock provider after this fix. PII `auto` was also changed to avoid auto-downloading a spaCy model; it stays on regex unless Presidio is explicitly selected.
- Live Gemini request with the replacement key and `gemini-2.5-flash`: returned HTTP 404 `NOT_FOUND` with a message that new projects cannot use this 2.5 model and should move to Gemini 3.8 Flash. The local model setting and source defaults were updated to `gemini-3.8-flash`. A successful 3.8 answer has not yet been confirmed. The API key value was never printed.
- Provider error display: errors are now summarized in the UI and state that there was no fallback generator, rather than displaying a full traceback. No API request silently switches to mock mode.
- Groq adapter local fake-client check: passed; verified endpoint, configured model, response text, and usage parsing without a network call. Live API check is intentionally deferred until the user adds `GROQ_API_KEY` to the ignored `.env` and chooses to test it.
- Chroma/Sentence Transformers completed one small offline held-out evaluation after the historical Application Control failure; cold-start-inclusive latency was high. See the updated Phase 0 addendum and `EVALUATION_RESULTS.md`.

## Files changed in Phase 1

- `llm.py`
- `baseline.py`
- `middleware.py`
- `app.py`
- `requirements.txt`
- `.env.example`
- `.env` (local ignored file; key moved here, value omitted from this report)
- `README.md`
- `demo.md`
- `progress.md`

## Remaining Phase 1 item

Run one live benign handbook query with a configured provider and verify provider/model metadata, generated response, source grounding, and secured-path behavior. Google's model catalog lists the stable model endpoint and documents the restriction on 2.5 access for new projects: [Gemini API models](https://ai.google.dev/gemini-api/docs/models). No key value is included in this report.

## Groq provider handoff (2026-11-16)

The user wants to try Groq because Gemini generation is returning temporary service errors. The UI and evaluation CLI now accept `groq`; the provider uses the existing OpenAI SDK with Groq's documented compatibility base URL and default model `openai/gpt-oss-20b`. The local fake-client check passed without network access. Live service, account model permissions, and answer quality remain unverified. Add `GROQ_API_KEY` to the ignored local `.env` (not `.env.example`), then select Groq in the app. Optional `RAG_LLM_PROVIDER=groq` makes it the default. The model ID is configurable with `GROQ_MODEL`. See [Groq OpenAI compatibility docs](https://console.groq.com/docs/openai) and [supported models](https://console.groq.com/docs/models).
