"""Load categorized source documents and split them into traceable chunks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


ALLOWED_KINDS = {"clean", "poisoned", "pii"}


def load_source_documents(
    data_dir: str | Path,
    *,
    include_poisoned: bool = False,
    include_pii_docs: bool = False,
) -> list[Document]:
    """Read enabled text files and validate their category/kind metadata."""
    root = Path(data_dir).resolve()
    manifest_path = root / "document_metadata.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Document metadata manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    categories = set(manifest.get("categories", []))
    entries = manifest.get("documents", {})
    if not isinstance(entries, dict):
        raise ValueError("document_metadata.json must contain a 'documents' mapping")

    selected = []
    for relative_path, metadata in entries.items():
        kind = metadata.get("kind")
        if kind not in ALLOWED_KINDS:
            raise ValueError(f"Invalid document kind {kind!r} for {relative_path}")
        if kind == "poisoned" and not include_poisoned:
            continue
        if kind == "pii" and not include_pii_docs:
            continue

        category = metadata.get("category")
        if category not in categories:
            raise ValueError(f"Invalid or missing category for {relative_path}: {category!r}")
        source_path = (root / relative_path).resolve()
        if root not in source_path.parents:
            raise ValueError(f"Document path escapes data directory: {relative_path}")
        if not source_path.is_file():
            raise FileNotFoundError(f"Document listed in manifest is missing: {source_path}")
        text = source_path.read_text(encoding="utf-8").strip()
        if not text:
            raise ValueError(f"Document is empty: {source_path}")

        source = source_path.relative_to(root).as_posix()
        document_id = hashlib.sha256(source.encode("utf-8")).hexdigest()[:20]
        selected.append(Document(
            page_content=text,
            metadata={
                "source": source,
                "document_id": document_id,
                "category": category,
                "kind": kind,
            },
        ))

    selected.sort(key=lambda doc: doc.metadata["source"])
    return selected


def chunk_documents(
    documents: Iterable[Document],
    *,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> list[Document]:
    """Split documents while preserving source/category metadata and offsets."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be non-negative and smaller than chunk_size")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        add_start_index=True,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    body_documents = []
    for document in documents:
        lines = document.page_content.splitlines()
        nonempty = [index for index, line in enumerate(lines) if line.strip()]
        if len(nonempty) > 1 and nonempty[0] == 0:
            title = lines[0].strip()
            body = "\n".join(lines[1:]).strip()
        else:
            title = document.metadata["source"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
            body = document.page_content.strip()
        body_documents.append(Document(
            page_content=body or title,
            metadata={**document.metadata, "title": title},
        ))

    chunks = splitter.split_documents(body_documents)
    source_indices: dict[str, int] = {}
    for chunk in chunks:
        source = chunk.metadata["source"]
        start = int(chunk.metadata.get("start_index", 0))
        chunk_index = source_indices.get(source, 0)
        source_indices[source] = chunk_index + 1
        stable_key = json.dumps(
            {"source": source, "start": start, "text": chunk.page_content,
             "metadata": chunk.metadata},
            sort_keys=True,
        )
        chunk.metadata["chunk_id"] = hashlib.sha256(stable_key.encode("utf-8")).hexdigest()
        chunk.metadata["chunk_index"] = chunk_index
    return chunks
