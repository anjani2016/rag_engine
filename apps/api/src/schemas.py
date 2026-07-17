"""Pydantic request/response schemas for the RAG API."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

DocType = Literal["admin", "quotations", "datasheets", "reports"]
SubjectDocType = Literal["quotations", "datasheets", "reports"]
AnalyzeMode = Literal["review_against_admin", "compare_documents"]


class HealthResponse(BaseModel):
    """Service and dependency health snapshot."""

    status: str
    chat_model: str
    embed_model: str
    ollama_reachable: bool
    chroma_path: str
    indexed_chunks: int


class DocTypeStats(BaseModel):
    """Per document-type stats inside a project."""

    doc_type: str
    chunk_count: int
    sources: list[str]


class ProjectInfo(BaseModel):
    """Project folder and index summary."""

    name: str
    path: str
    indexed_chunks: int
    sources: list[str]
    doc_types: list[DocTypeStats]
    on_disk: bool


class ProjectsResponse(BaseModel):
    """List of available projects."""

    projects: list[ProjectInfo]
    total_chunks: int


class CreateProjectRequest(BaseModel):
    """Create a new project folder tree."""

    name: str = Field(..., min_length=2, max_length=80)


class QueryRequest(BaseModel):
    """User question against a single project."""

    project: str = Field(..., min_length=2, max_length=80)
    question: str = Field(..., min_length=3, max_length=4000)
    doc_type: DocType | None = None
    top_k: int | None = Field(default=None, ge=1, le=20)


class AnalyzeRequest(BaseModel):
    """User-directed review or head-to-head document comparison."""

    project: str = Field(..., min_length=2, max_length=80)
    mode: AnalyzeMode = "review_against_admin"
    # Review mode: which peer folder/file to evaluate against admin/
    subject_doc_type: SubjectDocType = "quotations"
    subject_source: str | None = Field(default=None, max_length=260)
    # Compare mode: any two peer documents
    doc_type_a: SubjectDocType | None = None
    source_a: str | None = Field(default=None, max_length=260)
    doc_type_b: SubjectDocType | None = None
    source_b: str | None = Field(default=None, max_length=260)
    # Free-text intent, e.g. "track progress vs master schedule"
    focus: str = Field(default="", max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=20)

    @model_validator(mode="after")
    def validate_mode_inputs(self) -> "AnalyzeRequest":
        """Validate fields required by the selected analysis mode."""
        if self.mode == "compare_documents":
            missing = [
                name
                for name, value in (
                    ("doc_type_a", self.doc_type_a),
                    ("source_a", self.source_a),
                    ("doc_type_b", self.doc_type_b),
                    ("source_b", self.source_b),
                )
                if not value
            ]
            if missing:
                raise ValueError(
                    "compare_documents requires doc_type_a, source_a, doc_type_b, source_b"
                )
            same_file = (
                self.doc_type_a == self.doc_type_b
                and (self.source_a or "").strip() == (self.source_b or "").strip()
            )
            if same_file:
                raise ValueError("Document A and Document B must be different")
        return self


class Citation(BaseModel):
    """A retrieved chunk shown as evidence."""

    source: str
    project: str
    doc_type: str
    page: int | None = None
    score: float | None = None
    excerpt: str
    role: str | None = None


class QueryResponse(BaseModel):
    """Grounded answer with citations."""

    answer: str
    citations: list[Citation]
    model: str
    project: str


class AnalysisResponse(BaseModel):
    """Structured document review for a project."""

    project: str
    mode: AnalyzeMode
    baseline: str = "admin"
    subject_doc_type: SubjectDocType | None = None
    subject_source: str | None = None
    document_a: str | None = None
    document_b: str | None = None
    focus: str = ""
    summary: str
    concerns: list[str]
    positives: list[str]
    negatives: list[str]
    action_points: list[str]
    citations: list[Citation]
    model: str


class IngestResponse(BaseModel):
    """Result of an ingest operation."""

    files_processed: int
    chunks_indexed: int
    project: str
    doc_type: str | None = None
    sources: list[str]
