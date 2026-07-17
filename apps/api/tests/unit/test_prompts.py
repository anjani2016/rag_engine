"""Unit tests for prompt assembly and analysis parsing."""

from src.engine.prompts import (
    RetrievedPassage,
    build_compare_prompt,
    build_review_prompt,
    build_user_prompt,
    parse_analysis_json,
)
from src.engine.rag import assemble_chat_messages, assemble_compare_messages


def test_build_user_prompt_includes_citations_and_question() -> None:
    passages = [
        RetrievedPassage(
            source="ITB-001.md",
            project="coastal-gas-compression",
            doc_type="admin",
            page=1,
            text="Bid bond is 5% of bid price.",
            score=0.9,
            role="baseline",
        )
    ]
    prompt = build_user_prompt("What is the bid bond?", passages)
    assert "ITB-001.md" in prompt
    assert "Bid bond is 5%" in prompt


def test_review_prompt_separates_baseline_and_subject() -> None:
    baseline = [
        RetrievedPassage(
            source="MASTER-SCHEDULE.md",
            project="demo",
            doc_type="admin",
            page=1,
            text="M3 delivery 2026-10-15.",
            role="baseline",
        )
    ]
    subject = [
        RetrievedPassage(
            source="PROGRESS.md",
            project="demo",
            doc_type="reports",
            page=1,
            text="M3 forecast 2026-11-05.",
            role="subject",
        )
    ]
    prompt = build_review_prompt(
        "demo",
        "reports",
        "PROGRESS.md",
        "track progress vs master schedule",
        baseline,
        subject,
    )
    assert "BASELINE" in prompt
    assert "SUBJECT" in prompt
    assert "track progress" in prompt
    assert "MASTER-SCHEDULE.md" in prompt


def test_compare_prompt_labels_both_documents() -> None:
    baseline = [
        RetrievedPassage(
            source="MASTER-SCHEDULE.md",
            project="demo",
            doc_type="admin",
            page=1,
            text="Plan of record",
            role="baseline",
        )
    ]
    doc_a = [
        RetrievedPassage(
            source="PROGRESS-W12.md",
            project="demo",
            doc_type="reports",
            page=1,
            text="21 days late",
            role="document_a",
        )
    ]
    doc_b = [
        RetrievedPassage(
            source="VQ-ACME.md",
            project="demo",
            doc_type="quotations",
            page=1,
            text="46 week delivery",
            role="document_b",
        )
    ]
    prompt = build_compare_prompt(
        "demo",
        "compare progress against quote commitments",
        baseline,
        doc_a,
        doc_b,
        "reports/PROGRESS-W12.md",
        "quotations/VQ-ACME.md",
    )
    assert "DOCUMENT A" in prompt
    assert "DOCUMENT B" in prompt
    assert "compare progress" in prompt


def test_assemble_compare_messages() -> None:
    messages = assemble_compare_messages("demo", "focus", [], [], [], "a", "b")
    assert "Compare DOCUMENT A" in messages[0]["content"]
    assert messages[1]["role"] == "user"


def test_parse_analysis_json_normalizes_lists() -> None:
    raw = """
    {
      "summary": "Delivery slipped versus master schedule.",
      "concerns": ["M3 21 days late"],
      "positives": ["IFC drawings issued"],
      "negatives": ["Acoustic study hold"],
      "action_points": ["Approve acoustic study PO"]
    }
    """
    parsed = parse_analysis_json(raw)
    assert "slipped" in parsed["summary"]
    assert parsed["concerns"] == ["M3 21 days late"]


def test_assemble_chat_messages_has_system_and_user() -> None:
    messages = assemble_chat_messages("Hello?", [])
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
