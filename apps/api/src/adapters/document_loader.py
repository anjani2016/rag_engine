"""Load text from PDF, Markdown, plain text, and DOCX files."""

from __future__ import annotations

import logging
from pathlib import Path

import fitz
from docx import Document

from src.engine.chunking import TextBlock
from src.exceptions import DocumentLoadError, ValidationError

logger = logging.getLogger(__name__)

SUPPORTED = {".pdf", ".md", ".txt", ".docx"}


def load_document(path: Path, project: str, doc_type: str) -> list[TextBlock]:
    """Load a single document into page-aware text blocks.

    Args:
        path: Absolute path to the file.
        project: Project slug (folder name).
        doc_type: Document category folder (admin, quotations, …).

    Returns:
        List of TextBlock units ready for chunking.
    """
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValidationError(f"Unsupported file type: {suffix}")
    if not path.is_file():
        raise DocumentLoadError(f"File not found: {path}")

    try:
        if suffix == ".pdf":
            return _load_pdf(path, project, doc_type)
        if suffix == ".docx":
            return _load_docx(path, project, doc_type)
        return _load_text(path, project, doc_type)
    except (ValidationError, DocumentLoadError):
        raise
    except Exception as exc:
        logger.error("Failed to load document %s", path, exc_info=True)
        raise DocumentLoadError(f"Failed to load {path.name}: {exc}") from exc


def iter_documents(root: Path) -> list[Path]:
    """List supported documents under a directory recursively."""
    if not root.exists():
        return []
    files = [
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED and not path.name.startswith(".")
    ]
    return sorted(files)


def _load_pdf(path: Path, project: str, doc_type: str) -> list[TextBlock]:
    """Extract text per PDF page using PyMuPDF."""
    blocks: list[TextBlock] = []
    with fitz.open(path) as doc:
        if doc.page_count == 0:
            raise DocumentLoadError(f"PDF has no pages: {path.name}")
        for page_index in range(doc.page_count):
            page = doc.load_page(page_index)
            text = page.get_text("text") or ""
            if text.strip():
                blocks.append(
                    TextBlock(
                        text=text,
                        source=path.name,
                        project=project,
                        doc_type=doc_type,
                        page=page_index + 1,
                    )
                )
    if not blocks:
        raise DocumentLoadError(
            f"No extractable text in {path.name}. Scanned PDFs need OCR (out of scope)."
        )
    return blocks


def _load_text(path: Path, project: str, doc_type: str) -> list[TextBlock]:
    """Load UTF-8 markdown or plain text as a single block."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="latin-1")
    if not text.strip():
        raise DocumentLoadError(f"Empty text file: {path.name}")
    return [
        TextBlock(text=text, source=path.name, project=project, doc_type=doc_type, page=1)
    ]


def _load_docx(path: Path, project: str, doc_type: str) -> list[TextBlock]:
    """Load paragraphs from a Word document."""
    document = Document(str(path))
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    text = "\n\n".join(paragraphs)
    if not text:
        raise DocumentLoadError(f"Empty DOCX: {path.name}")
    return [
        TextBlock(text=text, source=path.name, project=project, doc_type=doc_type, page=1)
    ]
