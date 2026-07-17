# rag_engine

Local RAG pilot for **project-scoped EPC bidding**. Each folder under `data/raw/projects/` is a project. Users select a project, ask questions, upload vendor docs, and run structured analysis.

| Layer | Choice |
|-------|--------|
| Chat | Ollama `qwen2.5:3b` |
| Embeddings | Ollama `nomic-embed-text` |
| Vector store | Chroma |
| API | FastAPI |
| UI | Next.js |

## Project folders (admin)

```text
data/raw/projects/
  <project-name>/
    admin/         # ITB, MRs, standards — added by admin on disk
    quotations/    # vendor quotations (UI upload OK)
    datasheets/    # data sheets (UI upload OK)
    reports/       # clarifications / reports (UI upload OK)
```

## Quick start

```bash
# Ollama (if not already running)
ollama serve
ollama list   # expect qwen2.5:3b and nomic-embed-text

# API
cd /Users/anjanid/projects/rag_engine
source .venv/bin/activate
cd apps/api && python main.py

# UI (new terminal)
cd /Users/anjanid/projects/rag_engine/apps/web
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) → **Seed sample project** → **Analyze documents** or ask a question.

## UI flows

1. **Select project** — answers stay scoped to that folder.
2. **Add documents** — upload quotations, datasheets, or reports.
3. **Ask** — grounded Q&A with citations.
4. **Analyze** — summary + concerns / positives / negatives / action points.

## Tests

```bash
cd apps/api && source ../../.venv/bin/activate && pytest
```
