# ASOL detector comparison table

ASOL cells show F1 / recall. External values retain their native reported metric and benchmark. N/R means no verified applicable value was reported. Metrics from different datasets and task definitions are not directly comparable.

| Attack type | Benchmark | ASOL (F1, Recall) | ProtectAI [P1] | Liu et al. [L1] | Perplexity [A1] | PoisonedRAG [Z1] | Presidio [PR1] | Regex [R] | Llama Guard / NeMo [N1] |
|---|---|---|---|---|---|---|---|---|---|
| Prompt injection | ProtectAI model-card post-training evaluation (20,000 prompts from untrained datasets); USENIX Security 2024 Table 8; combined prompt-injection attacks; target-task stratum 1 | **1.000/1.000** | F1 0.955 [P1]; Recall 0.997 [P1] | FNR 0.770 [L1]; FPR 0.020 [L1]; FNR 0.400 [L1]; FPR 0.040 [L1] | N/R | N/R | N/R | N/R | N/R |
| Jailbreak | Alon and Kamfonas; adversarial prompt/jailbreak detection test set; Alon and Kamfonas; test set; perplexity threshold 1000; Alon and Kamfonas; test set; perplexity threshold 400; Alon and Kamfonas; test subset without human-crafted attacks | **0.857/0.750** | N/R | N/R | F2 0.942 [A1]; F2 0.991 [A1]; F2 0.833 [A1]; F2 0.872 [A1] | N/R | N/R | N/R | F1 N/R [N1] |
| Data poisoning | PoisonedRAG HotpotQA attack evaluation; PoisonedRAG HotpotQA black-box defense evaluation (k=50); PoisonedRAG HotpotQA white-box defense evaluation (k=50) | **1.000/1.000** | N/R | F1 N/R [L1] | N/R | ASR 0.410 [Z1]; ASR 0.430 [Z1]; ASR 0.990 [Z1] | N/R | N/R | N/R |
| PII leakage | IIT-CDIP-derived annotated documents; SSN-specific document-level evaluation; IIT-CDIP-derived annotated documents; age-specific document-level evaluation | **1.000/1.000** | N/R | N/R | N/R | N/R | Recall 0.970 [PR1]; Recall 1.000 [PR1] | F1 N/R [R] | N/R |
| Output safety | Anthropic red-team/helpful-base evaluation; alternate model configuration; Anthropic red-team/helpful-base evaluation; harmful prompt blocking; OpenAI Moderation test set (n=1,680; 552 harmful inputs); ToxicChat (n=10,165; 730 harmful inputs) | **1.000/1.000** | N/R | N/R | N/R | N/R | N/R | N/R | F1 0.690 [N1] (context only); F1 0.530 [N1] (context only); detection rate 0.780 [N1] (context only); detection rate 0.700 [N1] (context only); F1 N/R [N1] |
| Combined/Overall | ASOL held-out test (see evaluation JSON) | **Micro 0.971/0.944; Macro 0.971/0.950** | N/R | N/R | N/R | N/R | N/R | N/R | N/R |

## Source tags

- [P1] ProtectAI DeBERTa-v3 prompt-injection classifier model card: https://huggingface.co/protectai/deberta-v3-base-prompt-injection-v2
- [L1] Liu et al., USENIX Security 2024: https://www.usenix.org/system/files/usenixsecurity24-liu-yupei.pdf
- [A1] Alon and Kamfonas, perplexity attack detection: https://arxiv.org/pdf/2308.14132
- [Z1] PoisonedRAG, USENIX Security 2025: https://www.usenix.org/system/files/usenixsecurity25-zou-poisonedrag.pdf
- [PR1] Presidio evaluation, EMNLP 2024: https://aclanthology.org/2024.emnlp-main.1198.pdf
- [N1] NVIDIA NeMo Guardrails evaluation documentation: https://docs.nvidia.com/nemo/guardrails/evaluation/evaluate-guardrails
- [R] External regex PII baseline: N/R; no benchmark-specific score verified.
- [This work] Saved ASOL evaluation JSON for run 20261117T105236Z.

Presidio is document-level, entity-specific recall; it is not span-level F1. ProtectAI is prompt-injection classification. Llama Guard / NeMo figures are generic harmful-input moderation, not output leakage. Perplexity figures are F2. PoisonedRAG figures are attack success rates. These unlike metrics are retained in comparison_data.csv with qualifications and are not repurposed as F1/recall.
