"""
AF3 — Contextual Assistant Chat (RAG).

Teacher: sees gap profiles, assignment history, trends for their class.
Parent:  sees ONLY their linked child's data (enforced at query layer).

Every exchange is logged to chat_logs for audit.
"""

from __future__ import annotations
import google.generativeai as genai
from app.config import get_settings
from app.graph.knowledge_graph import get_concept_display_names

settings = get_settings()
_model = None

REDIRECT_MESSAGE = (
    "I can help with questions about a student's progress, gaps, "
    "explanations of concepts, or suggested interventions. "
    "Please rephrase your question in one of those areas."
)


def _get_model():
    global _model
    if _model is None:
        genai.configure(api_key=settings.google_api_key)
        _model = genai.GenerativeModel("gemini-2.5-flash")
    return _model


def _classify_question(question: str) -> str:
    response = _get_model().generate_content(
        f"Classify this question into exactly one category: "
        f"intervention, explanation, progress, general, out_of_scope.\n\n"
        f"Question: {question}\n\nRespond with only the category word, nothing else."
    )
    return response.text.strip().lower()


def _build_teacher_context(db_data: dict) -> str:
    lines = []
    if db_data.get("student_summaries"):
        lines.append("=== Class Gap Summary ===")
        for s in db_data["student_summaries"]:
            lines.append(f"Student: {s['name']}")
            lines.append(f"  Gaps: {', '.join(s.get('gaps', []))}")
            lines.append(f"  Root causes: {', '.join(s.get('root_causes', []))}")
    if db_data.get("recent_assignments"):
        lines.append("\n=== Recent Assignments ===")
        for a in db_data["recent_assignments"]:
            lines.append(f"- {a['title']} ({a['date']}): {a['summary']}")
    return "\n".join(lines) or "No data available yet."


def _build_parent_context(db_data: dict) -> str:
    lines = []
    if db_data.get("student_name"):
        lines.append(f"Student: {db_data['student_name']}")
    if db_data.get("gap_profiles"):
        display = get_concept_display_names("maths")
        lines.append("\nRecent assessment results:")
        for gp in db_data["gap_profiles"]:
            name = display.get(gp["concept_node_id"], gp["concept_node_id"])
            lines.append(f"  - {name}: {gp['status']}")
    if db_data.get("recent_report"):
        lines.append(f"\nLatest report summary: {db_data['recent_report']}")
    return "\n".join(lines) or "No data available yet."


def answer_question(
    question: str,
    role: str,
    db_data: dict,
    assignment_count: int = 0,
) -> dict:
    """
    role: "teacher" | "parent"
    Returns {"response": str, "confidence_flag": bool, "category": str}
    """
    try:
        category = _classify_question(question)
    except Exception:
        category = "general"

    if category == "out_of_scope":
        return {"response": REDIRECT_MESSAGE, "confidence_flag": False, "category": "out_of_scope"}

    context = (
        _build_teacher_context(db_data) if role == "teacher"
        else _build_parent_context(db_data)
    )

    confidence_flag = assignment_count < 2
    preamble = (
        "⚠️ Note: Limited data — fewer than 2 assignments on record. "
        "This response is based on very early observations.\n\n"
        if confidence_flag else ""
    )

    prompt = f"""You are a helpful assistant for a {role} in a primary school.
Answer ONLY from the context below. If the answer isn't in the context, say so clearly.

=== Context ===
{context}

=== Question ===
{question}

{preamble}Respond in plain, friendly language. Be concise (2-4 sentences)."""

    try:
        response = _get_model().generate_content(prompt)
        response_text = preamble + response.text.strip()
    except Exception as e:
        response_text = f"I'm unable to answer right now. Error: {str(e)}"

    return {"response": response_text, "confidence_flag": confidence_flag, "category": category}
