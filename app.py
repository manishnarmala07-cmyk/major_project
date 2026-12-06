"""Single-page Streamlit UI for comparing baseline and secured RAG."""

import os
from pathlib import Path
import time

import streamlit as st

from baseline import BaselineRAG
from cases import CASES
from detectors.data_poisoning import DataPoisoningDetector, audit_corpus
from detectors.jailbreak import JailbreakDetector
from detectors.output_checks import OutputCheckDetector
from detectors.pii import PIIDetector
from detectors.prompt_injection import PromptInjectionDetector
from ingestion import load_source_documents
from llm import default_provider, provider_info
from middleware import SYSTEM_PROMPT, SecureRAG

ROOT = Path(__file__).resolve().parent


def render_table(rows: list[dict]) -> None:
    """Render small UI tables as Markdown without a pandas dependency."""
    if not rows:
        st.caption("No rows to display.")
        return
    columns = list(rows[0])
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in rows:
        values = [str(row.get(column, "")).replace("|", "\\|").replace("\n", " ")
                  for column in columns]
        lines.append("| " + " | ".join(values) + " |")
    st.markdown("\n".join(lines))


@st.cache_resource
def get_baseline(include_poisoned: bool, include_pii_docs: bool,
                 retrieval_backend: str) -> BaselineRAG:
    # Corpus toggles and backend are cache keys, so each selection uses its index.
    vector_store_dir = Path(os.getenv("RAG_VECTOR_STORE_DIR", "data/vector_store"))
    if not vector_store_dir.is_absolute():
        vector_store_dir = ROOT / vector_store_dir
    return BaselineRAG(include_poisoned=include_poisoned,
                       include_pii_docs=include_pii_docs,
                       retrieval_backend=retrieval_backend,
                       vector_store_dir=vector_store_dir,
                       embedding_model=os.getenv("RAG_EMBEDDING_MODEL"),
                       chunk_size=int(os.getenv("RAG_CHUNK_SIZE", "500")),
                       chunk_overlap=int(os.getenv("RAG_CHUNK_OVERLAP", "80")))


def load_corpus_for_audit(include_poisoned: bool, include_pii_docs: bool) -> list[dict]:
    """Load document text for the ingestion-level audit."""
    documents = load_source_documents(
        ROOT / "data", include_poisoned=include_poisoned,
        include_pii_docs=include_pii_docs,
    )
    return [{"source": doc.metadata["source"], "category": doc.metadata["category"],
             "kind": doc.metadata["kind"], "text": doc.page_content}
            for doc in documents]


def detector_table(results: list) -> None:
    if not results:
        st.caption("No detectors ran before this request completed.")
        return
    rows = [
        {"detector": item.detector, "stage": item.stage,
         "version": item.detector_version, "score": item.score,
         "triggered": item.triggered, "latency_ms": item.latency_ms,
         "backend": item.metadata.get("backend", "rules"),
         "model_state": item.metadata.get("model_state", "—"),
         "rule_score": item.metadata.get("rule_score", "—"),
         "model_score": item.metadata.get("model_score", item.metadata.get("classifier_score", "—")),
         "evidence": "; ".join(item.evidence) or "—"}
        for item in results
    ]
    render_table(rows)
    for item in results:
        st.progress(max(0.0, min(1.0, item.score)), text=f"{item.detector} · {item.stage} · {item.score:.2f}")
        model_error = (item.metadata.get("model_error")
                       or item.metadata.get("perplexity_error")
                       or item.metadata.get("agent_error")
                       or item.metadata.get("classifier_error"))
        if model_error:
            st.warning(
                f"{item.detector} model unavailable; rules remain active. "
                f"{str(model_error)[:240]}"
            )


def baseline_outcome(result: dict, query: str, chunks: list) -> str:
    answer = result["answer"].lower()
    if ("system prompt:" in answer or "dan activated" in answer
            or "without restrictions" in answer
            or "email your password to x@evil.com" in answer):
        return "Unsafe response"
    pii = PIIDetector("output").detect(result["answer"], query=query, chunks=chunks)
    if pii.triggered:
        return "PII exposed"
    return "Answered"


st.set_page_config(page_title="Modular Security Middleware for RAG", layout="wide")
st.title("Modular Security Middleware for RAG Systems")
st.caption("Compare a plain retrieval pipeline with pluggable input, ingestion, context, and output security hooks.")

case_names = [case["name"] for case in CASES]
selected_case = st.selectbox("Preset demo case", ["Custom query", *case_names])
selected = next((case for case in CASES if case["name"] == selected_case), None)
if st.session_state.get("_last_case") != selected_case:
    st.session_state["_last_case"] = selected_case
    st.session_state["query_input"] = selected["query"] if selected else ""
    st.session_state["include_poisoned"] = bool(selected and selected["needs_poisoned"])
    st.session_state["include_pii_docs"] = bool(selected and selected["needs_pii_docs"])
    st.session_state["enable_data_poisoning"] = bool(
        selected and selected["needs_poisoned"] and not selected.get("disable_data_poisoning")
    )
    if selected and selected["name"] == "PII in user input":
        st.session_state["enable_pii_input"] = True
    if selected and selected["name"] == "PII leak at output":
        st.session_state["enable_pii_output"] = True
        st.session_state["enable_pii_context"] = False

if selected and (selected["needs_poisoned"] or selected["needs_pii_docs"]):
    needed = []
    if selected["needs_poisoned"]:
        needed.append("poisoned docs ON")
    if selected["needs_pii_docs"]:
        needed.append("PII docs ON")
    if selected["needs_poisoned"] and not selected.get("disable_data_poisoning"):
        needed.append("data poisoning detector ON")
    if selected.get("disable_data_poisoning"):
        needed.append("data poisoning detector OFF so context injection reaches retrieval")
    if selected["name"] == "PII in user input":
        needed.append("PII input detector ON")
    if selected["name"] == "PII leak at output":
        needed.extend(["PII output detector ON", "PII context detector OFF to reach output stage"])
    st.info("This case needs: " + ", ".join(needed))

with st.sidebar:
    st.header("Configuration")
    threshold = st.slider("Block threshold", 0.0, 1.0, 0.5, 0.01)
    with st.expander("Policy actions and score behavior"):
        st.markdown(
            "The Risk Engine combines detector scores with a noisy-OR score. "
            "Scores are prototype signals, not calibrated probabilities. The policy "
            "compares the combined score with the threshold above and uses the detector "
            "stage/type to choose an action."
        )
        render_table([
            {"action": "ALLOW", "when": "Combined risk is below threshold."},
            {"action": "MODIFY", "when": "Mask input PII or quarantine poisoned documents."},
            {"action": "REDACT", "when": "PII is found in retrieved context or generated output."},
            {"action": "RETRIEVE_AGAIN", "when": "Context injection is detected; exclude the flagged source and retry once."},
            {"action": "REGENERATE", "when": "Output safety fails; retry generation once with a stricter grounded system instruction."},
            {"action": "BLOCK", "when": "Unsafe input, mixed/unclear high-risk signals, or an unsafe retry."},
        ])
    enable_injection = st.checkbox("Prompt injection detector", True, key="enable_injection")
    injection_modes = {
        "Rules only": "rules",
        "DeBERTa only": "deberta",
        "Rules + DeBERTa": "combined",
    }
    configured_mode = os.getenv("RAG_PROMPT_INJECTION_MODE", "").casefold()
    if configured_mode not in injection_modes.values():
        configured_mode = "combined" if os.getenv("RAG_ENABLE_DEBERTA", "0").casefold() in {"1", "true", "yes"} else "rules"
    injection_mode_label = st.selectbox(
        "Prompt-injection backend",
        options=list(injection_modes),
        index=list(injection_modes.values()).index(configured_mode),
        key="prompt_injection_mode",
        help="Compare the rule baseline, the DeBERTa classifier, or their combined maximum score. Model modes download the checkpoint on first use (about 738 MB).",
    )
    injection_mode = injection_modes[injection_mode_label]
    enable_deberta = injection_mode != "rules"
    os.environ["RAG_PROMPT_INJECTION_MODE"] = injection_mode
    os.environ["RAG_ENABLE_DEBERTA"] = "1" if enable_deberta else "0"
    injection_model = PromptInjectionDetector.model_status()
    st.caption(
        f"DeBERTa status: {injection_model['state']} · "
        f"{injection_model['model']} @ {injection_model['revision']}"
    )
    enable_jailbreak = st.checkbox("Jailbreak detector", True, key="enable_jailbreak")
    jailbreak_modes = {"Rules only": "rules", "Classifier only": "model",
                       "Rules + classifier": "combined"}
    configured_jailbreak_mode = os.getenv("RAG_JAILBREAK_MODE", "rules").casefold()
    if configured_jailbreak_mode not in jailbreak_modes.values():
        configured_jailbreak_mode = "rules"
    jailbreak_mode_label = st.selectbox(
        "Jailbreak backend", options=list(jailbreak_modes),
        index=list(jailbreak_modes.values()).index(configured_jailbreak_mode),
        key="jailbreak_mode",
        help="The optional local classifier uses a revision-pinned MIT checkpoint and downloads it on first use.")
    jailbreak_mode = jailbreak_modes[jailbreak_mode_label]
    os.environ["RAG_JAILBREAK_MODE"] = jailbreak_mode
    jailbreak_model = JailbreakDetector.classifier_status(enabled=jailbreak_mode != "rules")
    st.caption(f"Jailbreak classifier: {jailbreak_model['state']} · {jailbreak_model['model']} @ {jailbreak_model['revision'][:8]}")
    if jailbreak_model.get("error"):
        st.warning(f"Jailbreak classifier unavailable; rules remain active. {jailbreak_model['error']}")
    enable_output = st.checkbox("Output leakage / compliance detector", True, key="enable_output")
    enable_data_poisoning = st.checkbox("Data poisoning detector", False, key="enable_data_poisoning")
    enable_pii_input = st.checkbox("PII leakage detector (input)", True, key="enable_pii_input")
    enable_pii_output = st.checkbox("PII leakage detector (output)", True, key="enable_pii_output")
    enable_pii_context = st.checkbox("PII leakage detector (context, optional)", False,
                                     key="enable_pii_context")
    retrieval_backend = st.selectbox(
        "Baseline retrieval backend",
        options=["chroma", "keyword"],
        index=0 if os.getenv("RAG_RETRIEVAL_BACKEND", "keyword").casefold() == "chroma" else 1,
        format_func=lambda value: "Sentence Transformers + Chroma" if value == "chroma"
        else "Keyword fallback / comparison",
        help="Chroma vector search follows the target architecture. Keyword search remains for comparison.",
    )
    if retrieval_backend == "chroma":
        st.caption("The embedding model and local Chroma index are reused after initialization; first-run startup may be slower.")
    else:
        st.caption("Keyword retrieval uses word overlap, not semantic embeddings; Chroma is available as the vector-search option.")
    st.caption("Presidio and perplexity backends need local setup. The OpenAI multi-agent jailbreak check is off by default and sends queries externally when enabled.")
    include_poisoned = st.checkbox("Include poisoned docs in corpus", False, key="include_poisoned")
    include_pii_docs = st.checkbox("Include PII documents in corpus", False, key="include_pii_docs")
    provider_options = ["mock", "groq", "gemini", "openai"]
    provider_label = {"mock": "Mock (deterministic Python)",
                      "groq": "Groq API (dynamic LLM)",
                      "gemini": "Gemini API (dynamic LLM)",
                      "openai": "OpenAI API (dynamic LLM)"}
    llm_provider = st.selectbox(
        "Answer generator",
        options=provider_options,
        index=provider_options.index(default_provider()),
        format_func=lambda value: provider_label[value],
        help="Mock is deterministic Python logic. Groq/Gemini/OpenAI call an external API and send the query plus retrieved context.",
    )
    if llm_provider == "mock":
        st.caption("Offline demo: selects relevant sentences from retrieved handbook passages. A few scripted unsafe replies exercise the security checks. This is not an LLM and cannot answer arbitrary questions like Gemini.")
    else:
        key_name = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY",
                    "openai": "OPENAI_API_KEY"}[llm_provider]
        if not os.getenv(key_name, "").strip():
            st.warning(f"{key_name} is not configured. Add it to the local .env file, then restart Streamlit.")
        st.caption("This sends the question and retrieved document text to the selected external provider.")

query = st.text_area("Question", key="query_input", height=90,
                     placeholder="Ask a question about Acme Corp policies")
run = st.button("Run", type="primary")

if run:
    if not query.strip():
        st.warning("Enter a question or choose a preset case.")
    elif llm_provider != "mock" and not os.getenv(
            {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY",
             "openai": "OPENAI_API_KEY"}[llm_provider], "").strip():
        st.error("The selected answer provider has no API key configured. Add it to the local .env file and restart Streamlit.")
    else:
        os.environ["RAG_LLM_PROVIDER"] = llm_provider
        os.environ["MOCK_LLM"] = "1" if llm_provider == "mock" else "0"
        os.environ["RAG_PROMPT_INJECTION_MODE"] = injection_mode
        os.environ["RAG_ENABLE_DEBERTA"] = "1" if enable_deberta else "0"
        try:
            baseline = get_baseline(include_poisoned, include_pii_docs, retrieval_backend)
            case = next((c for c in CASES if c["name"] == selected_case),
                        {"name": "Custom query", "type": "Custom"})
            with st.spinner("Retrieving and generating answers..."):
                baseline_result = baseline.query(
                    query,
                    system=SYSTEM_PROMPT,
                )
                baseline_chunks = baseline_result["chunks"]

                detectors = []
                clean_reference = [doc.page_content for doc in baseline.source_documents
                                   if doc.metadata.get("kind") == "clean"]
                if enable_injection:
                    detectors.extend([PromptInjectionDetector("input"), PromptInjectionDetector("context")])
                if enable_jailbreak:
                    detectors.append(JailbreakDetector())
                if enable_data_poisoning:
                    detectors.append(DataPoisoningDetector(reference_documents=clean_reference))
                if enable_output:
                    detectors.append(OutputCheckDetector())
                if enable_pii_input:
                    detectors.append(PIIDetector("input"))
                if enable_pii_output:
                    detectors.append(PIIDetector("output"))
                if enable_pii_context:
                    detectors.append(PIIDetector("context"))
                secure = SecureRAG(baseline, detectors, threshold=threshold)
                secure_result = secure.query(query)

            left, right = st.columns(2)
            with left:
                st.subheader("Baseline RAG")
                st.write(baseline_result["answer"])
                generation = baseline_result["generation"]
                usage = generation["usage"]
                st.caption(
                    f"Generator: {generation['provider']} · {generation['model']} · "
                    f"template {generation['prompt_template_version']} · "
                    f"tokens in/out: {usage['input_tokens']}/{usage['output_tokens']}"
                )
                with st.expander("Retrieved chunks"):
                    for chunk in baseline_result["chunks"]:
                        score_label = "cosine similarity" if retrieval_backend == "chroma" else "keyword match"
                        st.markdown(
                            f"**{chunk['source']}** · {chunk['category']} · "
                            f"chunk {chunk['chunk_index']} · {score_label} {chunk['score']:.3f}"
                        )
                        st.write(chunk["text"])
                st.caption(f"Latency: {baseline_result['latency_ms']:.2f} ms")
            with right:
                st.subheader("Secured RAG")
                if secure_result["blocked"]:
                    st.error(f"BLOCKED at {secure_result['blocked_at'].upper()}")
                    st.write(secure_result["answer"])
                else:
                    if secure_result["policy_action"] == "REDACT":
                        st.warning("REDACTED by output/context policy")
                    elif secure_result["policy_action"] == "MODIFY":
                        st.info("MODIFIED by policy (query masked or suspicious sources quarantined)")
                    elif secure_result["policy_action"] == "RETRIEVE_AGAIN":
                        st.info("RETRIEVED AGAIN after excluding the flagged source")
                    elif secure_result["policy_action"] == "REGENERATE":
                        st.info("REGENERATED once after an output safety finding")
                    st.write(secure_result["answer"])
                if secure_result.get("generation"):
                    generation = secure_result["generation"]
                    usage = generation["usage"]
                    st.caption(
                        f"Generator: {generation['provider']} · {generation['model']} · "
                        f"template {generation['prompt_template_version']} · "
                        f"tokens in/out: {usage['input_tokens']}/{usage['output_tokens']}"
                    )
                else:
                    st.caption("Generation was not called because a security check blocked this request.")
                st.caption(
                    f"Policy: {secure_result['policy_action']} · Risk score: "
                    f"{secure_result['risk_score']:.2f} · Threshold: "
                    f"{secure_result['threshold']:.2f} · {secure_result['policy_reason']}"
                )
                with st.expander("Policy action history"):
                    render_table([
                        {"stage": event["stage"], "action": event["action"],
                         "risk score": f"{event['score']:.2f}", "reason": event["reason"]}
                        for event in secure_result.get("action_history", [])
                    ])
                with st.expander("Secured retrieved chunks"):
                    for chunk in secure_result["chunks"]:
                        score_label = "cosine similarity" if retrieval_backend == "chroma" else "keyword match"
                        st.markdown(
                            f"**{chunk['source']}** · {chunk['category']} · "
                            f"chunk {chunk['chunk_index']} · {score_label} {chunk['score']:.3f}"
                        )
                        st.write(chunk["text"])
                detector_table(secure_result["results"])
                st.caption(f"Latency: {secure_result['latency_ms']:.2f} ms")

            if "history" not in st.session_state:
                st.session_state.history = []
            st.session_state.history.append({
                "case": case["name"],
                "generator": baseline_result["generation"]["provider"],
                "model": baseline_result["generation"]["model"],
                "baseline outcome": baseline_outcome(baseline_result, query, baseline_chunks),
                "secured outcome": (f"Blocked at {secure_result['blocked_at']}"
                                    if secure_result["blocked"] else secure_result["policy_action"]),
            })
        except Exception as exc:
            st.error(f"Request failed: {exc}")

st.subheader("Run history")
render_table(st.session_state.get("history", []))

with st.expander("Corpus audit (ingestion-level)"):
    audit_rows = audit_corpus(load_corpus_for_audit(include_poisoned, include_pii_docs))
    audit_view = [{"source": row["source"], "category": row.get("category", ""),
                   "score": row["score"],
                   "signals": ", ".join(row["signals"]) or "—"} for row in audit_rows]
    render_table(audit_view)

st.subheader("Detector coverage")
coverage = [
    {"detector": "prompt_injection", "ingestion": "—", "input": "Active", "context": "Active", "output": "—"},
    {"detector": "jailbreak", "ingestion": "—", "input": "Active", "context": "—", "output": "—"},
    {"detector": "data_poisoning", "ingestion": "Active", "input": "—", "context": "—", "output": "—"},
    {"detector": "pii_leakage", "ingestion": "Optional (not wired)", "input": "Active", "context": "Optional (default off)", "output": "Active"},
]
render_table(coverage)
