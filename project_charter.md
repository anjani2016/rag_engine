# Project Charter — rag_engine

## Problem
EPC bidding teams and engineering reviewers must answer questions from large, mixed corpora: project bid packages and bulky standards (ASTM, ASME, API, AWS). Searching PDFs manually is slow and error-prone for a pilot showcase.

## Goals
- Run a **fully local** RAG pilot on ~16GB RAM (Apple Silicon friendly).
- Organize corpora as **project folders**; admin seeds `admin/`, users add quotations / datasheets / reports.
- Answer project questions with **cited chunks**; **analyze** docs into concerns / positives / negatives / action points.
- Showcase stack: **Ollama (Qwen2.5:3b) + Chroma + FastAPI + Next.js**.

## Non-goals
- Cloud LLM calls or multi-tenant SaaS.
- Fine-tuning or training custom models.
- Shipping copyrighted ASTM/ASME/API/AWS PDFs in-repo (users supply their own).

## Users
- Demo audience (executives / engineering leads).
- Bid engineers reviewing vendor packages against an ITB.

## Success metrics
- Select a project and ask scoped questions with citations.
- Upload a quotation/datasheet/report and re-index without restart.
- Analysis returns structured concerns / positives / negatives / action points.

## Tech stack
| Layer | Choice |
|-------|--------|
| Chat model | `qwen2.5:3b` via Ollama |
| Embeddings | `nomic-embed-text` via Ollama |
| Vector store | Chroma (persistent) |
| API | FastAPI (Python 3.10+) |
| UI | Next.js (App Router) |
| Docs | `data/raw/projects/<project>/{admin,quotations,datasheets,reports}` |

## Risks
- 3B model may miss nuance on dense code language — mitigate with tight retrieval + citations.
- Huge PDFs can be slow to parse — use page-aware chunking and size limits.
- Copyrighted standards must remain user-owned files.

## Milestones
1. Scaffold monorepo + living docs.
2. Ingest + query API with citations.
3. Next.js upload/chat showcase UI.
4. Sample EPC/standards-style corpus for demos.
