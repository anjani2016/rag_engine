"""Unit tests for pure chunking engine."""

from src.engine.chunking import TextBlock, chunk_blocks


def test_chunk_blocks_respects_size_and_overlap() -> None:
    text = ("Paragraph one about piping design. " * 20) + "\n\n" + ("Paragraph two about welding. " * 20)
    blocks = [
        TextBlock(
            text=text,
            source="demo.md",
            project="coastal-gas-compression",
            doc_type="admin",
            page=1,
        )
    ]
    chunks = chunk_blocks(blocks, chunk_size=200, chunk_overlap=40)
    assert len(chunks) > 1
    assert all(len(chunk.text) <= 220 for chunk in chunks)
    assert chunks[0].project == "coastal-gas-compression"
    assert chunks[0].doc_type == "admin"


def test_empty_block_skipped() -> None:
    blocks = [
        TextBlock(
            text="   \n\n",
            source="empty.txt",
            project="demo",
            doc_type="reports",
            page=1,
        )
    ]
    assert chunk_blocks(blocks, chunk_size=100, chunk_overlap=20) == []
