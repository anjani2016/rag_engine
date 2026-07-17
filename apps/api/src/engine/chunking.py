"""Pure document chunking helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextBlock:
    """Raw text unit before chunking (e.g. a PDF page)."""

    text: str
    source: str
    project: str
    doc_type: str
    page: int | None = None


@dataclass(frozen=True)
class Chunk:
    """Indexed text chunk with provenance metadata."""

    chunk_id: str
    text: str
    source: str
    project: str
    doc_type: str
    page: int | None
    index: int


def chunk_blocks(
    blocks: list[TextBlock],
    chunk_size: int,
    chunk_overlap: int,
) -> list[Chunk]:
    """Split text blocks into overlapping character windows.

    Args:
        blocks: Page- or file-level text units.
        chunk_size: Target characters per chunk.
        chunk_overlap: Overlap between consecutive windows.

    Returns:
        Ordered list of chunks with stable ids.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be in [0, chunk_size)")

    chunks: list[Chunk] = []
    global_index = 0
    for block in blocks:
        cleaned = _normalize_whitespace(block.text)
        if not cleaned:
            continue
        windows = _window_text(cleaned, chunk_size, chunk_overlap)
        for local_idx, window in enumerate(windows):
            chunk_id = _make_chunk_id(block.project, block.doc_type, block.source, block.page, local_idx)
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=window,
                    source=block.source,
                    project=block.project,
                    doc_type=block.doc_type,
                    page=block.page,
                    index=global_index,
                )
            )
            global_index += 1
    return chunks


def _normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace while preserving paragraph breaks."""
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
    paragraphs: list[str] = []
    buffer: list[str] = []
    for line in lines:
        if line:
            buffer.append(line)
            continue
        if buffer:
            paragraphs.append(" ".join(buffer))
            buffer = []
    if buffer:
        paragraphs.append(" ".join(buffer))
    return "\n\n".join(paragraphs).strip()


def _window_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Create overlapping windows, preferring paragraph boundaries."""
    if len(text) <= chunk_size:
        return [text]

    step = max(chunk_size - chunk_overlap, 1)
    windows: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            boundary = text.rfind("\n\n", start, end)
            if boundary > start + chunk_size // 3:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            windows.append(piece)
        if end >= length:
            break
        start = max(end - chunk_overlap, start + step)
    return windows


def _make_chunk_id(
    project: str,
    doc_type: str,
    source: str,
    page: int | None,
    local_idx: int,
) -> str:
    """Build a deterministic chunk identifier."""
    page_part = f"p{page}" if page is not None else "pna"
    safe = lambda value: value.replace("/", "_").replace(" ", "_")
    return f"{safe(project)}::{safe(doc_type)}::{safe(source)}::{page_part}::{local_idx}"
