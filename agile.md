# Agile log

## 2026-07-16 — Project-scoped workspace UI

**Situation.** Showcase needed project folders (not flat epc/standards), user uploads for quotations/datasheets/reports, and an analysis view for bid review.

**Turn.** Restructured corpus to `data/raw/projects/<project>/{admin,quotations,datasheets,reports}`. API now lists/creates projects, scopes query/analyze by project, and returns structured concerns/positives/negatives/action points. Next.js UI rebuilt around project select + Ask / Analyze.

**Outcome.** Sample project `coastal-gas-compression` includes admin pack plus synthetic vendor quote, datasheet, and clarification report.

**Blog angle.** Treat each bid as a folder, then let the model act as a first-pass bid desk analyst.

## 2026-07-16 — Pilot kickoff

**Situation.** Empty `rag_engine` repo; need a local RAG showcase that fits 16GB RAM for EPC bidding packages and bulky engineering standards PDFs.

**Turn.** Chose Ollama `qwen2.5:3b` + `nomic-embed-text`, Chroma, FastAPI API, and Next.js UI. Dual collections: `epc` (project bidding) and `standards` (ASTM/ASME/API/AWS-style specs). Page-aware PDF chunking with citations. Synthetic sample docs only — no copyrighted standards in git.

**Outcome.** Monorepo scaffolded for an offline demo path: pull models → ingest → chat with sources.

**Blog angle.** How a laptop-sized open-weight stack can demo “ask your bid package / code” without sending drawings or specs to the cloud.
