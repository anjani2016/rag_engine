"""Persistent Chroma vector store adapter."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import chromadb
from chromadb.api.models.Collection import Collection

from src.engine.chunking import Chunk
from src.engine.prompts import RetrievedPassage
from src.exceptions import VectorStoreError

logger = logging.getLogger(__name__)

COLLECTION_NAME = "project_chunks"


class ChromaStore:
    """Store and query embedded document chunks by project."""

    def __init__(self, persist_dir: Path):
        self.persist_dir = persist_dir
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        try:
            self._client = chromadb.PersistentClient(path=str(self.persist_dir))
            self._collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:
            logger.error("Failed to open Chroma at %s", persist_dir, exc_info=True)
            raise VectorStoreError(f"Unable to open vector store: {exc}") from exc

    @property
    def collection(self) -> Collection:
        """Expose the underlying Chroma collection."""
        return self._collection

    def count(self) -> int:
        """Return total indexed chunks."""
        return int(self._collection.count())

    def upsert_chunks(self, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        """Upsert chunks and their embeddings."""
        if len(chunks) != len(embeddings):
            raise VectorStoreError("chunks and embeddings length mismatch")
        if not chunks:
            return 0
        try:
            self._collection.upsert(
                ids=[chunk.chunk_id for chunk in chunks],
                documents=[chunk.text for chunk in chunks],
                embeddings=embeddings,
                metadatas=[_chunk_metadata(chunk) for chunk in chunks],
            )
            return len(chunks)
        except Exception as exc:
            logger.error("Chroma upsert failed", exc_info=True)
            raise VectorStoreError(f"Upsert failed: {exc}") from exc

    def query(
        self,
        embedding: list[float],
        top_k: int,
        project: str,
        doc_type: str | None = None,
        sources: list[str] | None = None,
        role: str | None = None,
    ) -> list[RetrievedPassage]:
        """Nearest-neighbor query scoped to a project (optional type/sources)."""
        where = _build_where(project=project, doc_type=doc_type, sources=sources)
        try:
            result = self._collection.query(
                query_embeddings=[embedding],
                n_results=max(top_k, 1),
                where=where,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            logger.error("Chroma query failed", exc_info=True)
            raise VectorStoreError(f"Query failed: {exc}") from exc
        return _to_passages(result, role=role)

    def stats_by_project(self) -> dict[str, dict[str, Any]]:
        """Aggregate chunk counts, doc types, and sources per project."""
        if self.count() == 0:
            return {}
        try:
            raw = self._collection.get(include=["metadatas"])
        except Exception as exc:
            logger.error("Chroma stats failed", exc_info=True)
            raise VectorStoreError(f"Stats failed: {exc}") from exc

        buckets: dict[str, dict[str, Any]] = {}
        for meta in raw.get("metadatas") or []:
            if not meta:
                continue
            project = str(meta.get("project", "unknown"))
            source = str(meta.get("source", "unknown"))
            doc_type = str(meta.get("doc_type", "unknown"))
            bucket = buckets.setdefault(
                project,
                {"chunk_count": 0, "sources": set(), "doc_types": {}},
            )
            bucket["chunk_count"] += 1
            bucket["sources"].add(source)
            type_bucket = bucket["doc_types"].setdefault(doc_type, {"count": 0, "sources": set()})
            type_bucket["count"] += 1
            type_bucket["sources"].add(source)

        for bucket in buckets.values():
            bucket["sources"] = sorted(bucket["sources"])
            bucket["doc_types"] = {
                name: {"count": payload["count"], "sources": sorted(payload["sources"])}
                for name, payload in sorted(bucket["doc_types"].items())
            }
        return buckets

    def delete_by_source(self, project: str, source: str) -> None:
        """Remove all chunks for a given project source filename."""
        try:
            self._collection.delete(where={"$and": [{"project": project}, {"source": source}]})
        except Exception as exc:
            logger.error("Failed deleting source %s/%s", project, source, exc_info=True)
            raise VectorStoreError(f"Delete failed for {project}/{source}: {exc}") from exc


def _chunk_metadata(chunk: Chunk) -> dict[str, Any]:
    """Serialize chunk metadata for Chroma."""
    meta: dict[str, Any] = {
        "source": chunk.source,
        "project": chunk.project,
        "doc_type": chunk.doc_type,
        "index": chunk.index,
    }
    if chunk.page is not None:
        meta["page"] = chunk.page
    return meta


def _build_where(
    project: str,
    doc_type: str | None = None,
    sources: list[str] | None = None,
) -> dict[str, Any]:
    """Build a Chroma where filter for project / doc type / sources."""
    clauses: list[dict[str, Any]] = [{"project": project}]
    if doc_type:
        clauses.append({"doc_type": doc_type})
    if sources:
        if len(sources) == 1:
            clauses.append({"source": sources[0]})
        else:
            clauses.append({"source": {"$in": sources}})
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _to_passages(
    result: dict[str, Any],
    role: str | None = None,
) -> list[RetrievedPassage]:
    """Convert a Chroma query payload into RetrievedPassage objects."""
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    passages: list[RetrievedPassage] = []
    for doc, meta, distance in zip(documents, metadatas, distances):
        if not doc:
            continue
        meta = meta or {}
        page_val = meta.get("page")
        page = int(page_val) if page_val is not None else None
        score = 1.0 - float(distance) if distance is not None else None
        passages.append(
            RetrievedPassage(
                source=str(meta.get("source", "unknown")),
                project=str(meta.get("project", "unknown")),
                doc_type=str(meta.get("doc_type", "unknown")),
                page=page,
                text=str(doc),
                score=score,
                role=role,
            )
        )
    return passages

