"""Pure orchestration helpers for RAG query and analysis assembly."""

from __future__ import annotations

from .prompts import (
    COMPARE_SYSTEM_PROMPT,
    REVIEW_SYSTEM_PROMPT,
    SYSTEM_PROMPT,
    RetrievedPassage,
    build_compare_prompt,
    build_review_prompt,
    build_user_prompt,
    parse_analysis_json,
    passages_to_excerpts,
)


def assemble_chat_messages(
    question: str,
    passages: list[RetrievedPassage],
) -> list[dict[str, str]]:
    """Build chat messages for the local LLM."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, passages)},
    ]


def assemble_review_messages(
    project: str,
    subject_doc_type: str,
    subject_source: str | None,
    focus: str,
    baseline: list[RetrievedPassage],
    subject: list[RetrievedPassage],
) -> list[dict[str, str]]:
    """Build messages for subject-vs-admin review."""
    return [
        {"role": "system", "content": REVIEW_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_review_prompt(
                project,
                subject_doc_type,
                subject_source,
                focus,
                baseline,
                subject,
            ),
        },
    ]


def assemble_compare_messages(
    project: str,
    focus: str,
    baseline: list[RetrievedPassage],
    document_a: list[RetrievedPassage],
    document_b: list[RetrievedPassage],
    label_a: str,
    label_b: str,
) -> list[dict[str, str]]:
    """Build messages for peer document comparison against admin baseline."""
    return [
        {"role": "system", "content": COMPARE_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_compare_prompt(
                project,
                focus,
                baseline,
                document_a,
                document_b,
                label_a,
                label_b,
            ),
        },
    ]


def citation_payload(passages: list[RetrievedPassage]) -> list[dict[str, object]]:
    """Serialize passages for the HTTP response layer."""
    return passages_to_excerpts(passages)


def analysis_from_model(raw: str) -> dict[str, object]:
    """Parse raw model output into a structured analysis dict."""
    return parse_analysis_json(raw)
