"""REST routes for projects, ingest, query, and analysis."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from src.api.deps import get_rag_service
from src.exceptions import RagEngineError, ValidationError
from src.schemas import (
    AnalyzeRequest,
    AnalysisResponse,
    CreateProjectRequest,
    HealthResponse,
    IngestResponse,
    ProjectInfo,
    ProjectsResponse,
    QueryRequest,
    QueryResponse,
)
from src.services.rag_service import RagService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health(service: RagService = Depends(get_rag_service)) -> HealthResponse:
    """Liveness and dependency check."""
    return service.health()


@router.get("/projects", response_model=ProjectsResponse)
def list_projects(service: RagService = Depends(get_rag_service)) -> ProjectsResponse:
    """List project folders available to users."""
    return service.list_projects()


@router.post("/projects", response_model=ProjectInfo)
def create_project(
    body: CreateProjectRequest,
    service: RagService = Depends(get_rag_service),
) -> ProjectInfo:
    """Create a project folder tree (admin convenience)."""
    try:
        return service.create_project(body.name)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/ingest/project", response_model=IngestResponse)
def ingest_project(
    project: str = Form(...),
    doc_type: str | None = Form(default=None),
    service: RagService = Depends(get_rag_service),
) -> IngestResponse:
    """Ingest documents from a project folder on disk."""
    try:
        return service.ingest_project(project, doc_type=doc_type or None)
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RagEngineError as exc:
        logger.error("Project ingest failed", exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/ingest/upload", response_model=IngestResponse)
async def ingest_upload(
    project: str = Form(...),
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    service: RagService = Depends(get_rag_service),
) -> IngestResponse:
    """Upload a user document (quotation / datasheet / report) into a project."""
    raw = await file.read()
    filename = file.filename or "upload.bin"
    try:
        return service.ingest_upload(
            project=project,
            doc_type=doc_type,
            filename=filename,
            data=raw,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RagEngineError as exc:
        logger.error("Upload ingest failed", exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/ingest/seed", response_model=IngestResponse)
def ingest_seed(service: RagService = Depends(get_rag_service)) -> IngestResponse:
    """Index the bundled sample project corpus."""
    try:
        return service.seed_sample_project()
    except RagEngineError as exc:
        logger.error("Seed ingest failed", exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/query", response_model=QueryResponse)
def query(
    body: QueryRequest,
    service: RagService = Depends(get_rag_service),
) -> QueryResponse:
    """Ask a grounded question against a selected project."""
    try:
        return service.query(
            project=body.project,
            question=body.question,
            doc_type=body.doc_type,
            top_k=body.top_k,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RagEngineError as exc:
        logger.error("Query failed", exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/analyze", response_model=AnalysisResponse)
def analyze(
    body: AnalyzeRequest,
    service: RagService = Depends(get_rag_service),
) -> AnalysisResponse:
    """Review peer docs against admin, or compare any two peer documents."""
    try:
        return service.analyze(
            project=body.project,
            mode=body.mode,
            subject_doc_type=body.subject_doc_type,
            subject_source=body.subject_source,
            focus=body.focus,
            doc_type_a=body.doc_type_a,
            source_a=body.source_a,
            doc_type_b=body.doc_type_b,
            source_b=body.source_b,
            top_k=body.top_k,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RagEngineError as exc:
        logger.error("Analyze failed", exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
