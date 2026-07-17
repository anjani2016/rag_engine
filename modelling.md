# Modelling

## Model overview
Retrieval-Augmented Generation over engineering corpora.

1. **Chunk** documents with page/section metadata.
2. **Embed** chunks with `nomic-embed-text`.
3. **Retrieve** top-k nearest neighbors (cosine) for a query.
4. **Generate** answers with `qwen2.5:3b` grounded only on retrieved context.

## Notation
- \(d_i\): document chunk \(i\) with text \(t_i\) and metadata \(m_i\)
- \(e(x)\): embedding vector of text \(x\)
- \(q\): user query
- \(k\): number of retrieved chunks (default 5)

## Methods
### Chunking
- Target size: ~900 characters, overlap ~150 (configurable).
- PDFs: split by page first, then window within page; retain `source`, `collection`, `page`.
- Prefer paragraph boundaries when possible.

### Retrieval
\[
\text{score}(q, d_i) = \cos(e(q), e(t_i))
\]
Return the \(k\) highest-scoring chunks. Prompt instructs the model to cite `source` / `page` and say when evidence is missing.

### Generation constraints
- Temperature low (≈0.2) for deterministic demos.
- Context window: only retrieved chunks + short system prompt (3B-friendly).

## Data assumptions
- User-supplied PDFs may be dense tables/drawings; OCR is out of scope for v1 (text layer only).
- Sample repo docs are synthetic stand-ins, not official standards text.

## Parameters
| Param | Default |
|-------|---------|
| `CHUNK_SIZE` | 900 |
| `CHUNK_OVERLAP` | 150 |
| `TOP_K` | 5 |
| Chat model | `qwen2.5:3b` |
| Embed model | `nomic-embed-text` |

## Validation
- Unit tests for chunking purity and prompt assembly.
- Manual demo: ask bid and standards questions; verify citations match uploaded files.

## Limitations
- No OCR for scanned PDFs.
- 3B model may hallucinate if retrieval misses; UI must show source snippets.
- Not a substitute for licensed code interpretation by a PE.
