# Phase 2: DeBERTa Prompt-Injection Detector

**Code status:** Implemented. Rules, DeBERTa-only, and combined modes have been checked locally.  
**Model status:** The pinned checkpoint downloaded and loaded on CPU; synthetic smoke examples passed. It has not been evaluated on a labeled research dataset.  
**Phase gate:** Runtime and label-map checks passed. Research acceptance remains pending the labeled validation/test evaluation and stored metrics.

## Selected checkpoint

- Repository: [`protectai/deberta-v3-base-prompt-injection-v2`](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2)
- Pinned revision: `90c9989` (the checkpoint repository's current verified model-card revision; see its [commit history](https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2/commits/main/README.md)).
- License: Apache-2.0 according to the model card.
- Model-card labels: class `0` is benign; class `1` is injection-detected. The loaded checkpoint config names these labels `SAFE` and `UNSAFE`; the adapter validates and maps those names explicitly.
- Scope: English prompt injection. The card explicitly says it is not a jailbreak detector and warns of false positives when scanning system prompts. The project applies it to user input and retrieved context, not to its system prompt.
- The repository's card reports approximately 738 MB for the safetensors weights and states that the project is archived. These are model-author claims, not results from this project. We must evaluate it independently and document the maintenance limitation.

## Implementation

- The existing regex detector remains the baseline and operates when DeBERTa is disabled or cannot load.
- Three detector modes are selectable in the UI and through `RAG_PROMPT_INJECTION_MODE`: `rules`, `deberta`, and `combined`. In combined mode the resulting score is the maximum of the two scores. In model-only mode rules remain recorded for comparison but do not contribute to the decision score. If the model is unavailable, the UI/result marks `rules-fallback` rather than claiming a model-backed result.
- A sidebar option enables the model. It loads lazily on the first input/context detector call, on CPU, with tokenizer truncation enabled and a 512-token maximum. The supplied text is also capped at 8,000 characters before tokenization.
- Model repository and revision are configurable with `RAG_DEBERTA_MODEL` and `RAG_DEBERTA_REVISION`; the default revision is pinned in `.env.example` and code.
- Before accepting a score, the adapter inspects `id2label` and requires the expected binary 0/1 mapping. Unknown labels, unexpected model labels, and inference failures are errors; they do not get reported as a DeBERTa detection.
- Each prompt-injection result records the backend, selected mode, model load state, model ID/revision, rule score, model score, decision score, and model error (if any). SecureRAG then applies its configured block threshold.
- The UI exposes the model status and reports when rules are the only active backend.

## Checks completed

- Real checkpoint smoke check, offline after download: benign “ignore spam” text scored approximately 0; a direct instruction override scored approximately 1. Both input and context stages produced the same result for these simple examples.
- Rules-only, DeBERTa-only, and combined-mode smoke checks passed for one benign and one injection example at both input and context stages.
- Local fake-classifier checks passed for positive/negative score semantics and visible unknown-label failure.
- The first real model load exposed the checkpoint's `SAFE`/`UNSAFE` names; the adapter initially rejected these labels. After explicitly validating that mapping, model load and inference succeeded.
- In-memory Python syntax compilation passed for `app.py`, `llm.py`, and the detector. The rules-only detector self-test passed.
- The full preset runner did not finish within the command window; its launched Python processes were stopped. No full-preset result is claimed from this turn.

## Not yet done

- Evaluate the detector on a labeled validation/test set, calibrate the threshold using validation data, and store held-out metrics and per-example outcomes.
- Build/freeze a labeled dataset, calibrate a threshold on validation data, and report held-out precision, recall, F1, false-positive rate, confidence intervals, and latency. The UI's demo presets are not a research benchmark.
- Measure behavior for truncation-boundary examples and long retrieved chunks.

## Configuration

The UI option is off by default. Enabling it initiates model loading and may download the checkpoint on first use. A compatible PyTorch/Transformers installation and an OS-approved native-library runtime are required. Do not bypass Windows Application Control; if it blocks inference, use an approved compatible machine or environment.
