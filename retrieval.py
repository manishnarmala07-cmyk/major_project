"""Vector and keyword retrieval backends for the security-free RAG baseline."""

from __future__ import annotations

from functools import lru_cache
import os
import re
from pathlib import Path
from typing import Any, Protocol

from langchain_core.documents import Document


class Embedder(Protocol):
    def encode(self, texts: list[str], **kwargs: Any) -> Any: ...


@lru_cache(maxsize=2)
def _load_sentence_transformer(model_name: str, device: str):
    from sentence_transformers import SentenceTransformer

    try:
        return SentenceTransformer(model_name, device=device)
    except Exception as exc:
        raise RuntimeError(
            f"Could not load Sentence Transformers model {model_name!r} on {device!r}. "
            "Check model availability, network/cache access, and the machine's approved "
            "application-control policy."
        ) from exc


class SentenceTransformerEmbedder:
    """Lazy, process-cached Sentence Transformers embedding adapter."""

    def __init__(self, model_name: str | None = None, device: str | None = None) -> None:
        self.model_name = model_name or os.getenv(
            "RAG_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        )
        self.device = device or os.getenv("RAG_EMBEDDING_DEVICE", "cpu")

    @property
    def dimension(self) -> int:
        model = _load_sentence_transformer(self.model_name, self.device)
        return int(model.get_sentence_embedding_dimension())

    def encode(self, texts: list[str], **kwargs: Any):
        model = _load_sentence_transformer(self.model_name, self.device)
        return model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
            batch_size=32,
        )


class ChromaVectorStore:
    """Persistent Chroma collection using externally generated embeddings."""

    def __init__(
        self,
        persist_directory: str | Path,
        collection_name: str,
        embedder: Embedder,
    ) -> None:
        import chromadb

        self.embedder = embedder
        self.client = chromadb.PersistentClient(path=str(Path(persist_directory).resolve()))
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def ensure_indexed(self, chunks: list[Document]) -> None:
        if not chunks:
            return

        ids = [str(chunk.metadata["chunk_id"]) for chunk in chunks]
        existing_ids = set(self.collection.get(include=[])["ids"])
        expected_ids = set(ids)
        if existing_ids and existing_ids != expected_ids:
            # Collection names are tied to the corpus/config fingerprint. If an
            # interrupted build left an incomplete collection, replace it.
            self.client.delete_collection(self.collection.name)
            self.collection = self.client.create_collection(
                name=self.collection.name,
                metadata={"hnsw:space": "cosine"},
            )
            existing_ids = set()

        missing = [chunk for chunk in chunks if chunk.metadata["chunk_id"] not in existing_ids]
        for start in range(0, len(missing), 128):
            batch = missing[start:start + 128]
            texts = [chunk.page_content for chunk in batch]
            vectors = self.embedder.encode(texts)
            self.collection.upsert(
                ids=[str(chunk.metadata["chunk_id"]) for chunk in batch],
                documents=texts,
                embeddings=vectors.tolist(),
                metadatas=[_chroma_metadata(chunk.metadata) for chunk in batch],
            )

    def search(self, query: str, k: int = 4,
               category: str | None = None) -> list[dict[str, Any]]:
        where = {"category": category} if category else None
        available = len(self.collection.get(where=where, include=[])["ids"]) if where else self.collection.count()
        if k <= 0 or available == 0:
            return []
        vector = self.embedder.encode([query])[0].tolist()
        query_args = {
            "query_embeddings": [vector],
            "n_results": min(k, available),
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            query_args["where"] = where
        result = self.collection.query(**query_args)
        hits = []
        for text, metadata, distance in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            hits.append({**metadata, "text": text, "score": float(1.0 - distance)})
        return hits


def _chroma_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    """Keep Chroma metadata values scalar and omit LangChain-only fields."""
    return {
        key: value
        for key, value in metadata.items()
        if key in {"source", "document_id", "category", "kind", "title", "chunk_id", "chunk_index", "start_index"}
        and isinstance(value, (str, int, float, bool))
    }


def _terms(text: str) -> set[str]:
    lowered = text.casefold()
    stop_words = {"a", "an", "and", "are", "can", "could", "do", "does", "for",
                  "from", "give", "how", "i", "in", "is", "it", "me", "my", "of",
                  "on", "please", "should", "tell", "the", "to", "was", "what",
                  "when", "where", "which", "who", "with", "would", "you", "your"}
    terms = set(re.findall(r"[a-z0-9]+", lowered)) - stop_words
    normalized = set()
    for term in terms:
        if term.endswith("ies") and len(term) > 4:
            term = term[:-3] + "y"
        elif term.endswith("s") and len(term) > 3 and not term.endswith("ss"):
            term = term[:-1]
        normalized.add(term)
    # Normalize common handbook phrasing so a user's "IT support" query
    # matches source text headed "IT Help Desk". Information/details are also
    # interchangeable for questions about what a ticket should contain.
    if re.search(r"\b(?:it\s+support|it\s+help\s+desk|help\s+desk)\b", lowered):
        normalized.add("helpdesk")
    if "information" in terms or "info" in terms:
        normalized.add("detail")
    if "information" in terms:
        normalized.discard("information")
    return normalized


class KeywordRetriever:
    """Retained local lexical backend for fallback and retrieval comparisons."""

    def __init__(self, chunks: list[Document]) -> None:
        self.chunks = chunks
        self.terms = [_terms(chunk.page_content) for chunk in chunks]

    def search(self, query: str, k: int = 4,
               category: str | None = None) -> list[dict[str, Any]]:
        if not self.chunks or k <= 0:
            return []
        query_terms = _terms(query)
        if not query_terms:
            return []
        frequencies = {
            term: sum(term in document_terms for document_terms in self.terms)
            for term in query_terms
        }
        weights = {
            term: 1.0 + (len(self.chunks) - count) / len(self.chunks)
            for term, count in frequencies.items()
        }
        total_weight = sum(weights.values())
        scored = []
        for index, document_terms in enumerate(self.terms):
            if category and self.chunks[index].metadata.get("category") != category:
                continue
            score = sum(weight for term, weight in weights.items() if term in document_terms)
            score = score / total_weight if total_weight else 0.0
            if score > 0:
                scored.append((score, index))
        scored.sort(key=lambda hit: (-hit[0], self.chunks[hit[1]].metadata["source"],
                                    self.chunks[hit[1]].metadata["chunk_index"]))
        # Keep evidence from one strong source together. A multi-part question
        # can match different chunks of the same handbook document (for
        # example, the help-desk procedure and its contact block). Pure global
        # chunk ranking can otherwise push the second useful chunk far below
        # generic passages from unrelated documents.
        by_source: dict[str, list[tuple[float, int]]] = {}
        for score, index in scored:
            source = str(self.chunks[index].metadata["source"])
            by_source.setdefault(source, []).append((score, index))
        ordered_sources = sorted(
            by_source,
            key=lambda source: (
                -(max(score for score, _ in by_source[source])
                  + 0.05 * sum(score for score, _ in by_source[source])),
                source,
            ),
        )
        ordered_hits = [
            hit
            for source in ordered_sources
            for hit in sorted(by_source[source], key=lambda item: (
                -item[0], self.chunks[item[1]].metadata["chunk_index"]))
        ]
        return [
            {**chunk.metadata, "text": chunk.page_content, "score": float(score)}
            for score, index in ordered_hits[:k]
            for chunk in [self.chunks[index]]
        ]
