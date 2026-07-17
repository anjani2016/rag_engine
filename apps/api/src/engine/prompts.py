"""Pure prompt assembly for grounded generation and document analysis."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievedPassage:
    """A passage selected for the LLM context window."""

    source: str
    project: str
    doc_type: str
    page: int | None
    text: str
    score: float | None = None
    role: str | None = None  # baseline | subject | document_a | document_b


SYSTEM_PROMPT = """You are a local engineering assistant for EPC project bidding.

Rules:
1. Answer ONLY using the provided context passages from the selected project.
2. If the context is insufficient, say you cannot find it in the indexed documents.
3. Cite sources inline like [source: filename, page N] when page is known.
4. Be concise and precise; prefer bullet points for requirements and criteria.
5. Do not invent clause numbers, prices, or acceptance criteria.
"""

REVIEW_SYSTEM_PROMPT = """You are a bid-review / project-controls analyst.

Evaluate SUBJECT documents ONLY against BASELINE documents from admin/
(client specifications, standards, rules, master plans).

Rules:
1. admin/ passages are the source of truth.
2. Do NOT judge the subject using other peer documents unless they appear in SUBJECT.
3. Follow the user's focus instruction closely (progress tracking, compliance, risks, etc.).
4. Return ONLY valid JSON (no markdown fences) with this exact shape:
{
  "summary": "2-4 sentence overview",
  "concerns": ["..."],
  "positives": ["..."],
  "negatives": ["..."],
  "action_points": ["..."]
}
5. Prefer empty lists over invented findings.
"""

COMPARE_SYSTEM_PROMPT = """You are a bid-review / project-controls analyst.

Compare DOCUMENT A and DOCUMENT B head-to-head.
Always use BASELINE admin/ documents (client specs, standards, rules, master plans)
as the shared evaluation criteria.

Rules:
1. Requirements and the plan of record come from BASELINE only.
2. Compare A vs B on the user's focus (e.g. progress vs schedule, commercial terms).
3. Call out which document is stronger/weaker when evidence exists.
4. Highlight slippage, gaps, contradictions, and recommended actions.
5. Return ONLY valid JSON (no markdown fences) with this exact shape:
{
  "summary": "2-4 sentence overview",
  "concerns": ["..."],
  "positives": ["..."],
  "negatives": ["..."],
  "action_points": ["..."]
}
6. Prefer empty lists over invented findings.
"""


def build_user_prompt(question: str, passages: list[RetrievedPassage]) -> str:
    """Assemble the user message with numbered context blocks."""
    if not passages:
        return (
            "Context:\n(No relevant passages were retrieved.)\n\n"
            f"Question: {question}\n\n"
            "Say that no relevant documents were found."
        )
    context = _format_context(passages)
    return (
        f"Context:\n{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the context. Include citations."
    )


def build_review_prompt(
    project: str,
    subject_doc_type: str,
    subject_source: str | None,
    focus: str,
    baseline: list[RetrievedPassage],
    subject: list[RetrievedPassage],
) -> str:
    """Assemble a review of subject docs against admin baseline."""
    target = subject_source or f"all files in {subject_doc_type}/"
    focus_line = focus.strip() or (
        f"Review {target} against client specifications, standards, and rules in admin/. "
        "Highlight concerns, positives, negatives, and actions."
    )
    return (
        f"Project: {project}\n"
        "Mode: review_against_admin\n"
        f"Subject type: {subject_doc_type}\n"
        f"Subject source: {target}\n"
        f"User focus: {focus_line}\n\n"
        "BASELINE (admin — client specs / standards / rules / master plan):\n"
        f"{_format_context(baseline) if baseline else '(none retrieved)'}\n\n"
        f"SUBJECT (under review):\n"
        f"{_format_context(subject) if subject else '(none retrieved)'}\n\n"
        "Evaluate SUBJECT only against BASELINE, following the user focus. Return JSON only."
    )


def build_compare_prompt(
    project: str,
    focus: str,
    baseline: list[RetrievedPassage],
    document_a: list[RetrievedPassage],
    document_b: list[RetrievedPassage],
    label_a: str,
    label_b: str,
) -> str:
    """Assemble a head-to-head comparison against admin baseline."""
    focus_line = focus.strip() or (
        f"Compare {label_a} vs {label_b} using admin baseline as the plan/spec of record."
    )
    return (
        f"Project: {project}\n"
        "Mode: compare_documents\n"
        f"Document A: {label_a}\n"
        f"Document B: {label_b}\n"
        f"User focus: {focus_line}\n\n"
        "BASELINE (admin — shared criteria / master plan / specs):\n"
        f"{_format_context(baseline) if baseline else '(none retrieved)'}\n\n"
        f"DOCUMENT A ({label_a}):\n"
        f"{_format_context(document_a) if document_a else '(none retrieved)'}\n\n"
        f"DOCUMENT B ({label_b}):\n"
        f"{_format_context(document_b) if document_b else '(none retrieved)'}\n\n"
        "Compare A vs B against BASELINE, following the user focus. Return JSON only."
    )


def parse_analysis_json(raw: str) -> dict[str, object]:
    """Parse model JSON into a normalized analysis dict."""
    payload = _extract_json_object(raw)
    return {
        "summary": str(payload.get("summary", "")).strip() or "No summary available.",
        "concerns": _as_str_list(payload.get("concerns")),
        "positives": _as_str_list(payload.get("positives")),
        "negatives": _as_str_list(payload.get("negatives")),
        "action_points": _as_str_list(payload.get("action_points")),
    }


def passages_to_excerpts(
    passages: list[RetrievedPassage],
    max_chars: int = 420,
) -> list[dict[str, object]]:
    """Convert passages into citation dicts for API responses."""
    citations: list[dict[str, object]] = []
    for passage in passages:
        excerpt = passage.text if len(passage.text) <= max_chars else f"{passage.text[:max_chars]}…"
        citations.append(
            {
                "source": passage.source,
                "project": passage.project,
                "doc_type": passage.doc_type,
                "page": passage.page,
                "score": passage.score,
                "excerpt": excerpt,
                "role": passage.role,
            }
        )
    return citations


def _format_context(passages: list[RetrievedPassage]) -> str:
    """Render numbered context blocks."""
    blocks: list[str] = []
    for idx, passage in enumerate(passages, start=1):
        page = f", page {passage.page}" if passage.page is not None else ""
        role = f" role={passage.role}" if passage.role else ""
        header = (
            f"[{idx}] source={passage.source}{page} "
            f"project={passage.project} type={passage.doc_type}{role}"
        )
        blocks.append(f"{header}\n{passage.text}")
    return "\n\n".join(blocks)


def _extract_json_object(raw: str) -> dict[str, object]:
    """Best-effort JSON object extraction from model output."""
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {
        "summary": text[:1200] if text else "Model did not return structured JSON.",
        "concerns": [],
        "positives": [],
        "negatives": [],
        "action_points": [],
    }


def _as_str_list(value: object) -> list[str]:
    """Normalize a JSON field into a list of non-empty strings."""
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]
