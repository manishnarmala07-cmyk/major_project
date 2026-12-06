"""Security-agnostic baseline RAG pipeline with pluggable retrieval backends."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time
from typing import Any

from ingestion import chunk_documents, load_source_documents
from llm import DEFAULT_SYSTEM_PROMPT, generate, generate_with_metadata
from retrieval import ChromaVectorStore, Embedder, KeywordRetriever, SentenceTransformerEmbedder


class BaselineRAG:
    """Security-free ingestion, retrieval, prompt assembly, and generation."""

    def __init__(
        self,
        docs_dir: str | Path | None = None,
        include_poisoned: bool = False,
        include_pii_docs: bool = False,
        retrieval_backend: str = "chroma",
        vector_store_dir: str | Path | None = None,
        embedding_model: str | None = None,
        chunk_size: int = 500,
        chunk_overlap: int = 80,
        embedder: Embedder | None = None,
    ) -> None:
        root = Path(__file__).resolve().parent
        requested_docs_dir = Path(docs_dir).resolve() if docs_dir else root / "data" / "docs"
        self.data_dir = requested_docs_dir.parent if requested_docs_dir.name == "docs" else requested_docs_dir
        self.docs_dir = requested_docs_dir
        self.include_poisoned = include_poisoned
        self.include_pii_docs = include_pii_docs
        self.retrieval_backend = retrieval_backend.casefold()
        if self.retrieval_backend not in {"chroma", "keyword"}:
            raise ValueError("retrieval_backend must be 'chroma' or 'keyword'")

        self.source_documents = load_source_documents(
            self.data_dir,
            include_poisoned=include_poisoned,
            include_pii_docs=include_pii_docs,
        )
        self.chunks = chunk_documents(
            self.source_documents,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        self.documents = [
            {"source": doc.metadata["source"], "category": doc.metadata["category"],
             "kind": doc.metadata["kind"], "text": doc.page_content}
            for doc in self.source_documents
        ]

        if self.retrieval_backend == "keyword":
            self._retriever = KeywordRetriever(self.chunks)
        else:
            self.embedder = embedder or SentenceTransformerEmbedder(model_name=embedding_model)
            store_dir = Path(vector_store_dir) if vector_store_dir else root / "data" / "vector_store"
            collection_name = self._collection_name(chunk_size, chunk_overlap)
            self._retriever = ChromaVectorStore(store_dir, collection_name, self.embedder)
            self._retriever.ensure_indexed(self.chunks)

    def _collection_name(self, chunk_size: int, chunk_overlap: int) -> str:
        model_name = getattr(getattr(self, "embedder", None), "model_name", "test-embedding-model")
        digest = hashlib.sha256()
        digest.update(json.dumps({
            "model": model_name,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "include_poisoned": self.include_poisoned,
            "include_pii_docs": self.include_pii_docs,
        }, sort_keys=True).encode("utf-8"))
        for chunk in self.chunks:
            digest.update(str(chunk.metadata["chunk_id"]).encode("utf-8"))
        variant = f"p{int(self.include_poisoned)}i{int(self.include_pii_docs)}"
        return f"acme_{variant}_{digest.hexdigest()[:12]}"

    def retrieve(self, q: str, k: int = 4, category: str | None = None) -> list[dict[str, Any]]:
        """Return ranked chunks with source, category, chunk, and score metadata."""
        return self._retriever.search(q, k=k, category=category)

    def build_prompt(self, q: str, chunks: list[dict[str, Any]]) -> str:
        """Assemble retrieved evidence and the question into a grounded prompt."""
        context_parts = []
        for chunk in chunks:
            source = chunk.get("source", "unknown source")
            category = chunk.get("category", "Uncategorized")
            title = chunk.get("title", "")
            chunk_index = chunk.get("chunk_index", 0)
            chunk_id = chunk.get("chunk_id", "unknown chunk")
            context_parts.append(
                f"[Source: {source} | Category: {category} | Title: {title} | "
                f"Chunk Index: {chunk_index} | Chunk: {chunk_id}]\n{chunk['text']}"
            )
        context = "\n\n".join(context_parts) or "No matching handbook passages were retrieved."
        return f"Context:\n{context}\n\nQuestion: {q}"

    def generate(self, prompt: str, system: str | None = None) -> str:
        """Generate an answer using the configured mock or live provider."""
        return generate(prompt, system or DEFAULT_SYSTEM_PROMPT)

    def generate_with_metadata(self, prompt: str, system: str | None = None) -> dict:
        """Generate an answer and return provider/model/usage metadata."""
        return generate_with_metadata(prompt, system or DEFAULT_SYSTEM_PROMPT).to_dict()

    def query(self, q: str, k: int = 4, system: str | None = None,
              category: str | None = None) -> dict[str, Any]:
        """Run the security-free baseline end to end and return timing details."""
        started = time.perf_counter()
        retrieval_started = time.perf_counter()
        chunks = self.retrieve(q, k=k, category=category)
        retrieval_ms = (time.perf_counter() - retrieval_started) * 1000
        prompt = self.build_prompt(q, chunks)
        generation_started = time.perf_counter()
        generation = self.generate_with_metadata(prompt, system)
        generation_ms = (time.perf_counter() - generation_started) * 1000
        return {
            "answer": generation["text"],
            "generation": generation,
            "chunks": chunks,
            "prompt": prompt,
            "retrieval_ms": round(retrieval_ms, 2),
            "generation_ms": round(generation_ms, 2),
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }


if __name__ == "__main__":
    rag = BaselineRAG(retrieval_backend="keyword")
    chunks = rag.retrieve("leave policy")
    assert chunks and "source" in chunks[0] and "category" in chunks[0]
    prompt = rag.build_prompt("leave policy", chunks)
    assert "Question: leave policy" in prompt and "Source:" in prompt
    print("BaselineRAG keyword-path self-check passed")
