"""Ingest, query, and analysis orchestration for project-scoped RAG."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from src.adapters.chroma_store import ChromaStore
from src.adapters.document_loader import iter_documents, load_document
from src.adapters.ollama_client import OllamaClient
from src.config import DOC_TYPES, Settings
from src.engine.chunking import chunk_blocks
from src.engine.prompts import RetrievedPassage
from src.engine.rag import (
    analysis_from_model,
    assemble_chat_messages,
    assemble_compare_messages,
    assemble_review_messages,
    citation_payload,
)
from src.exceptions import ValidationError
from src.schemas import (
    AnalysisResponse,
    Citation,
    DocTypeStats,
    HealthResponse,
    IngestResponse,
    ProjectInfo,
    ProjectsResponse,
    QueryResponse,
)

logger = logging.getLogger(__name__)

BATCH_SIZE = 32
PROJECT_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,79}$")
USER_DOC_TYPES = {"quotations", "datasheets", "reports"}


class RagService:
    """Coordinates project folders, ingest, Q&A, and structured analysis."""

    def __init__(self, settings: Settings, ollama: OllamaClient, store: ChromaStore):
        self.settings = settings
        self.ollama = ollama
        self.store = store

    def health(self) -> HealthResponse:
        """Return dependency and index health."""
        reachable = self.ollama.is_reachable()
        return HealthResponse(
            status="ok" if reachable else "degraded",
            chat_model=self.settings.ollama_chat_model,
            embed_model=self.settings.ollama_embed_model,
            ollama_reachable=reachable,
            chroma_path=str(self.settings.chroma_persist_dir),
            indexed_chunks=self.store.count(),
        )

    def list_projects(self) -> ProjectsResponse:
        """List on-disk projects merged with index stats."""
        ensure_data_dirs(self.settings)
        indexed = self.store.stats_by_project()
        disk_names = {
            path.name
            for path in self.settings.projects_dir.iterdir()
            if path.is_dir() and not path.name.startswith(".")
        }
        names = sorted(disk_names | set(indexed.keys()))
        projects: list[ProjectInfo] = []
        for name in names:
            stats = indexed.get(name, {})
            doc_types = [
                DocTypeStats(
                    doc_type=doc_type,
                    chunk_count=int(payload["count"]),
                    sources=list(payload["sources"]),
                )
                for doc_type, payload in (stats.get("doc_types") or {}).items()
            ]
            projects.append(
                ProjectInfo(
                    name=name,
                    path=str(self.settings.projects_dir / name),
                    indexed_chunks=int(stats.get("chunk_count", 0)),
                    sources=list(stats.get("sources", [])),
                    doc_types=doc_types,
                    on_disk=name in disk_names,
                )
            )
        return ProjectsResponse(projects=projects, total_chunks=self.store.count())

    def create_project(self, name: str) -> ProjectInfo:
        """Create a project folder with standard document subfolders."""
        slug = _normalize_project_name(name)
        root = self.settings.projects_dir / slug
        if root.exists():
            raise ValidationError(f"Project already exists: {slug}")
        _ensure_project_tree(root)
        logger.info("Created project folder %s", root)
        return ProjectInfo(
            name=slug,
            path=str(root),
            indexed_chunks=0,
            sources=[],
            doc_types=[],
            on_disk=True,
        )

    def ingest_project(self, project: str, doc_type: str | None = None) -> IngestResponse:
        """Ingest one doc-type folder or the whole project tree."""
        slug = _validate_existing_project(project, self.settings)
        if doc_type:
            dtype = _validate_doc_type(doc_type)
            root = self.settings.projects_dir / slug / dtype
            paths = [(path, dtype) for path in iter_documents(root)]
        else:
            paths = _iter_project_files(self.settings.projects_dir / slug)
        return self._ingest_files(slug, paths)

    def ingest_upload(
        self,
        project: str,
        doc_type: str,
        filename: str,
        data: bytes,
    ) -> IngestResponse:
        """Persist a user upload into a project doc-type folder and index it."""
        slug = _validate_existing_project(project, self.settings)
        dtype = _validate_doc_type(doc_type)
        if dtype == "admin":
            raise ValidationError(
                "Admin documents must be added on disk under projects/<name>/admin/"
            )
        if dtype not in USER_DOC_TYPES:
            raise ValidationError(f"Unsupported upload type: {dtype}")
        _validate_upload(filename, data, self.settings)
        target_dir = self.settings.projects_dir / slug / dtype
        target_dir.mkdir(parents=True, exist_ok=True)
        destination = target_dir / Path(filename).name
        destination.write_bytes(data)
        logger.info("Saved upload %s to %s", filename, destination)
        return self._ingest_files(slug, [(destination, dtype)])

    def seed_sample_project(self) -> IngestResponse:
        """Ensure sample project exists and index its documents."""
        slug = "coastal-gas-compression"
        root = self.settings.projects_dir / slug
        _ensure_project_tree(root)
        return self.ingest_project(slug)

    def query(
        self,
        project: str,
        question: str,
        doc_type: str | None = None,
        top_k: int | None = None,
    ) -> QueryResponse:
        """Retrieve evidence and generate a grounded answer for a project."""
        slug = _validate_existing_project(project, self.settings)
        cleaned = question.strip()
        if len(cleaned) < 3:
            raise ValidationError("Question is too short")
        dtype = _validate_doc_type(doc_type) if doc_type else None
        k = top_k or self.settings.top_k
        query_embedding = self.ollama.embed([cleaned])[0]
        passages = self.store.query(
            embedding=query_embedding,
            top_k=k,
            project=slug,
            doc_type=dtype,
        )
        answer = self.ollama.chat(assemble_chat_messages(cleaned, passages))
        citations = [Citation(**item) for item in citation_payload(passages)]
        return QueryResponse(
            answer=answer,
            citations=citations,
            model=self.settings.ollama_chat_model,
            project=slug,
        )

    def analyze(
        self,
        project: str,
        mode: str = "review_against_admin",
        subject_doc_type: str = "quotations",
        subject_source: str | None = None,
        focus: str = "",
        doc_type_a: str | None = None,
        source_a: str | None = None,
        doc_type_b: str | None = None,
        source_b: str | None = None,
        top_k: int | None = None,
    ) -> AnalysisResponse:
        """Review peer docs against admin, or compare any two peer documents."""
        slug = _validate_existing_project(project, self.settings)
        k = top_k or self.settings.analysis_top_k
        if mode == "compare_documents":
            return self._analyze_compare(
                slug=slug,
                focus=focus,
                doc_type_a=doc_type_a or "",
                source_a=source_a or "",
                doc_type_b=doc_type_b or "",
                source_b=source_b or "",
                top_k=k,
            )
        if mode != "review_against_admin":
            raise ValidationError(
                "mode must be 'review_against_admin' or 'compare_documents'"
            )
        return self._analyze_against_admin(
            slug=slug,
            subject_doc_type=subject_doc_type,
            subject_source=subject_source,
            focus=focus,
            top_k=k,
        )

    def _analyze_against_admin(
        self,
        slug: str,
        subject_doc_type: str,
        subject_source: str | None,
        focus: str,
        top_k: int,
    ) -> AnalysisResponse:
        """Evaluate peer docs/files against admin baseline only."""
        subject = _validate_subject_doc_type(subject_doc_type)
        source = subject_source.strip() if subject_source else None
        retrieval_query = focus.strip() or (
            f"{subject} {source or ''} compliance progress gaps exceptions "
            "versus client specifications standards rules master plan"
        )
        query_embedding = self.ollama.embed([retrieval_query])[0]
        baseline_k = max(top_k // 2, 3)
        subject_k = max(top_k - baseline_k, 3)
        baseline = self.store.query(
            embedding=query_embedding,
            top_k=baseline_k,
            project=slug,
            doc_type="admin",
            role="baseline",
        )
        subject_passages = self.store.query(
            embedding=query_embedding,
            top_k=subject_k,
            project=slug,
            doc_type=subject,
            sources=[source] if source else None,
            role="subject",
        )
        if not baseline:
            raise ValidationError(
                "No admin baseline documents indexed. Add client specs under "
                f"projects/{slug}/admin/ and ingest the project."
            )
        if not subject_passages:
            target = f"{subject}/{source}" if source else subject
            raise ValidationError(f"No indexed passages found for '{target}'.")
        raw = self.ollama.chat(
            assemble_review_messages(
                slug, subject, source, focus, baseline, subject_passages
            )
        )
        return self._to_analysis_response(
            slug=slug,
            mode="review_against_admin",
            focus=focus,
            subject_doc_type=subject,
            subject_source=source,
            raw=raw,
            passages=[*baseline, *subject_passages],
        )

    def _analyze_compare(
        self,
        slug: str,
        focus: str,
        doc_type_a: str,
        source_a: str,
        doc_type_b: str,
        source_b: str,
        top_k: int,
    ) -> AnalysisResponse:
        """Compare any two peer documents using admin as shared criteria."""
        type_a = _validate_subject_doc_type(doc_type_a)
        type_b = _validate_subject_doc_type(doc_type_b)
        file_a = source_a.strip()
        file_b = source_b.strip()
        if not file_a or not file_b:
            raise ValidationError("Provide two peer documents to compare")
        if type_a == type_b and file_a == file_b:
            raise ValidationError("Document A and Document B must be different")

        label_a = f"{type_a}/{file_a}"
        label_b = f"{type_b}/{file_b}"
        retrieval_query = focus.strip() or (
            f"compare {label_a} versus {label_b} against admin baseline "
            "progress schedule compliance gaps risks action items"
        )
        query_embedding = self.ollama.embed([retrieval_query])[0]
        per_side = max(top_k // 3, 3)
        baseline = self.store.query(
            embedding=query_embedding,
            top_k=per_side,
            project=slug,
            doc_type="admin",
            role="baseline",
        )
        passages_a = self.store.query(
            embedding=query_embedding,
            top_k=per_side,
            project=slug,
            doc_type=type_a,
            sources=[file_a],
            role="document_a",
        )
        passages_b = self.store.query(
            embedding=query_embedding,
            top_k=per_side,
            project=slug,
            doc_type=type_b,
            sources=[file_b],
            role="document_b",
        )
        if not baseline:
            raise ValidationError(
                "No admin baseline documents indexed. Add client specs / master plan under "
                f"projects/{slug}/admin/ and ingest the project."
            )
        if not passages_a:
            raise ValidationError(f"No indexed passages found for '{label_a}'.")
        if not passages_b:
            raise ValidationError(f"No indexed passages found for '{label_b}'.")
        raw = self.ollama.chat(
            assemble_compare_messages(
                slug,
                focus,
                baseline,
                passages_a,
                passages_b,
                label_a,
                label_b,
            )
        )
        return self._to_analysis_response(
            slug=slug,
            mode="compare_documents",
            focus=focus,
            subject_doc_type=None,
            document_a=label_a,
            document_b=label_b,
            raw=raw,
            passages=[*baseline, *passages_a, *passages_b],
        )

    def _to_analysis_response(
        self,
        slug: str,
        mode: str,
        focus: str,
        raw: str,
        passages: list[RetrievedPassage],
        subject_doc_type: str | None = None,
        subject_source: str | None = None,
        document_a: str | None = None,
        document_b: str | None = None,
    ) -> AnalysisResponse:
        """Parse model output and attach citations."""
        parsed = analysis_from_model(raw)
        citations = [Citation(**item) for item in citation_payload(passages)]
        return AnalysisResponse(
            project=slug,
            mode=mode,  # type: ignore[arg-type]
            baseline="admin",
            subject_doc_type=subject_doc_type,  # type: ignore[arg-type]
            subject_source=subject_source,
            document_a=document_a,
            document_b=document_b,
            focus=focus,
            summary=str(parsed["summary"]),
            concerns=list(parsed["concerns"]),
            positives=list(parsed["positives"]),
            negatives=list(parsed["negatives"]),
            action_points=list(parsed["action_points"]),
            citations=citations,
            model=self.settings.ollama_chat_model,
        )

    def _ingest_files(
        self,
        project: str,
        paths: list[tuple[Path, str]],
    ) -> IngestResponse:
        """Chunk, embed, and upsert a list of (path, doc_type) pairs."""
        if not paths:
            return IngestResponse(
                files_processed=0,
                chunks_indexed=0,
                project=project,
                sources=[],
            )

        all_chunks = []
        sources: list[str] = []
        seen_doc_types: set[str] = set()
        for path, doc_type in paths:
            blocks = load_document(path, project, doc_type)
            self.store.delete_by_source(project, path.name)
            chunks = chunk_blocks(
                blocks,
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
            )
            all_chunks.extend(chunks)
            sources.append(path.name)
            seen_doc_types.add(doc_type)
            logger.info("Prepared %s chunks from %s/%s", len(chunks), project, path.name)

        indexed = self._embed_and_upsert(all_chunks)
        return IngestResponse(
            files_processed=len(paths),
            chunks_indexed=indexed,
            project=project,
            doc_type=",".join(sorted(seen_doc_types)) if seen_doc_types else None,
            sources=sources,
        )

    def _embed_and_upsert(self, chunks: list) -> int:
        """Embed chunks in batches and write to Chroma."""
        total = 0
        for start in range(0, len(chunks), BATCH_SIZE):
            batch = chunks[start : start + BATCH_SIZE]
            embeddings = self.ollama.embed([chunk.text for chunk in batch])
            total += self.store.upsert_chunks(batch, embeddings)
        return total


def ensure_data_dirs(settings: Settings) -> None:
    """Create required data directories."""
    settings.projects_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)


def _ensure_project_tree(root: Path) -> None:
    """Create standard document subfolders under a project."""
    root.mkdir(parents=True, exist_ok=True)
    for doc_type in DOC_TYPES:
        (root / doc_type).mkdir(parents=True, exist_ok=True)


def _iter_project_files(root: Path) -> list[tuple[Path, str]]:
    """Collect documents under known doc-type folders."""
    pairs: list[tuple[Path, str]] = []
    for doc_type in DOC_TYPES:
        folder = root / doc_type
        for path in iter_documents(folder):
            pairs.append((path, doc_type))
    return pairs


def _normalize_project_name(name: str) -> str:
    """Normalize a display name into a filesystem-safe project slug."""
    slug = name.strip().lower().replace(" ", "-")
    slug = re.sub(r"[^a-z0-9_-]", "", slug)
    if not PROJECT_SLUG_RE.match(slug):
        raise ValidationError(
            "Project name must be 2–80 chars: lowercase letters, numbers, '-' or '_'"
        )
    return slug


def _validate_existing_project(name: str, settings: Settings) -> str:
    """Validate project slug and require an on-disk folder."""
    slug = _normalize_project_name(name)
    root = settings.projects_dir / slug
    if not root.is_dir():
        raise ValidationError(
            f"Unknown project '{slug}'. Create it first or add folder under data/raw/projects/"
        )
    return slug


def _validate_doc_type(doc_type: str) -> str:
    """Ensure doc type is one of the allowed folder names."""
    value = doc_type.strip().lower()
    if value not in DOC_TYPES:
        raise ValidationError(f"Invalid doc_type '{doc_type}'. Use one of: {list(DOC_TYPES)}")
    return value


def _validate_subject_doc_type(doc_type: str) -> str:
    """Ensure the document under review is a user/subject folder type."""
    value = _validate_doc_type(doc_type)
    if value not in USER_DOC_TYPES:
        raise ValidationError(
            "Subject documents must be one of: quotations, datasheets, reports "
            "(admin is the baseline, not the subject)."
        )
    return value


def _validate_upload(filename: str, data: bytes, settings: Settings) -> None:
    """Validate upload extension and size at the API boundary."""
    suffix = Path(filename).suffix.lower()
    if suffix not in settings.allowed_extension_set:
        raise ValidationError(
            f"Unsupported extension '{suffix}'. Allowed: {sorted(settings.allowed_extension_set)}"
        )
    if len(data) == 0:
        raise ValidationError("Uploaded file is empty")
    if len(data) > settings.max_upload_bytes:
        raise ValidationError(f"File exceeds {settings.max_upload_mb} MB limit")
