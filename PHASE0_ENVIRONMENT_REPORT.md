# Phase 0 Environment and Baseline Report

**Date:** 2026-11-13  
**Project:** `D:\MajorSep\rag-security`  
**Purpose:** Establish a reproducible starting point before integrating live generation or model-backed detectors.

## Environment observed

- Interpreter: project `.venv`, Python 3.13.14, 64-bit Windows.
- Installed package versions: Streamlit 1.64.0, PyTorch 2.14.0+cpu, Sentence Transformers 6.1.0, Transformers 5.17.0, ChromaDB 1.5.9, LangChain text splitters 1.1.3, OpenAI SDK 3.20.0, scikit-learn 1.9.1, pandas 3.0.6.
- Not installed in this venv at inspection: `google-genai`, `presidio-analyzer`, and `matplotlib`.
- The project directory does not contain Git metadata, so this report cannot tie outcomes to a Git commit hash.

## Checks performed

### Passed: keyword RAG + mock generation

The project interpreter ran `BaselineRAG(retrieval_backend="keyword")` with mock generation for the question “What should I do if my device setup fails?”. It retrieved four chunks; the first came from `docs/onboarding.txt`. The mock answer was grounded in the matching help-desk sentence. Reported query latency was 1.01 ms in this single local run; it is only a smoke check, not a benchmark.

### Blocked: Sentence Transformers / Chroma embedding path

Importing `sentence_transformers` failed while importing scikit-learn's `_openmp_helpers` native extension. Windows reported that an Application Control policy blocked the DLL. PyTorch itself imported and reported CPU-only operation, but the full ML import chain did not complete. Therefore the configured default Chroma embedding path is **not verified in this environment**.

This is an operating-system application-control block, not evidence that installing `torchvision` or retrying pip will fix the issue. Do not disable or bypass the policy. Use an administrator-approved compatible runtime or a permitted host for the embedding/model checks. Until then, keyword retrieval is the only verified local retrieval path in this report.

### Not yet checked

- Real API generation was not called. The OpenAI SDK is installed, but no credential was read or tested.
- Gemini provider is not integrated; the `google-genai` SDK is absent. A valid Gemini API credential and network access will be needed to verify live responses after integration.
- DeBERTa weights/model loading, Presidio NLP assets, local perplexity model loading, and external multi-agent checks were not run.
- No detector or paper metrics were computed in this phase.

## Current run command and limitation

The app can be launched from this directory with:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

However, current `.env.example` selects Chroma by default, and the Chroma/Sentence Transformers embedding path is blocked by the DLL policy above. For a temporary local mock demonstration using the verified keyword retriever, set the backend to `keyword` in the local environment configuration before launch. The exact one-command/fallback UX is planned for a later implementation phase.

## Phase 0 decision

The environment inventory and a working keyword/mock smoke path are recorded. The preferred vector/model runtime gate is **not passed**. Before claiming model-backed results, continue only in a runtime approved to load the required native libraries. Phase 1 can be implemented provider-neutrally, but live Gemini verification additionally requires a user-supplied API credential; no secret should be committed to the repository.

## Updated runtime check (2026-11-16)

A later run in the current approved execution context, with `HF_HUB_OFFLINE=1`, loaded the cached Sentence Transformers checkpoint and queried the persistent Chroma index without retrieval or generation errors. The paired five-question QA evaluation is reported in `EVALUATION_RESULTS.md`. Its first Chroma query took 51.9 seconds for model loading; the next four averaged 17.1 ms. This is too little data for stable latency claims. The earlier Application Control failure above remains an accurate historical observation and may still apply on the user's managed endpoint.

The evaluation was later expanded to the v1.4.0 held-out set of 25 QA questions. In that run, the first Chroma query took 24.2 seconds and the next 24 averaged 23.6 ms. See the v1.4.0 artifacts in `EVALUATION_RESULTS.md`; do not use the earlier five-question timing as the latest result.
