"""
AF2 — AI Intervention Resource Generator.

Generates targeted practice items via Gemini (free tier).
Each item is tagged back to a concept node so it feeds CF2's diagnostic loop.
"""

from __future__ import annotations
import json
import google.generativeai as genai
from app.config import get_settings
from app.graph.knowledge_graph import get_concept_display_names

settings = get_settings()
_model = None


def _get_model():
    global _model
    if _model is None:
        genai.configure(api_key=settings.google_api_key)
        _model = genai.GenerativeModel("gemini-2.5-flash")
    return _model


def generate_exercises(
    concept_node_id: str,
    error_type: str | None,
    student_name: str,
    subject: str = "maths",
    count: int = 4,
) -> list[dict]:
    """
    Returns list of {"question": str, "answer": str, "concept_node_id": str, "hint": str}.
    """
    display_names = get_concept_display_names(subject)
    concept_name = display_names.get(concept_node_id, concept_node_id)
    error_context = f"The student's specific error pattern: {error_type}." if error_type else ""

    prompt = f"""Generate {count} targeted practice questions for a primary school student
struggling with: {concept_name}
{error_context}

Make questions short, clear, and progressively harder. Include a brief hint for each.

Respond with valid JSON only (no markdown, no code fences):
[
  {{
    "question": "question text",
    "answer": "correct answer",
    "hint": "one-line hint for the student",
    "concept_node_id": "{concept_node_id}"
  }}
]"""

    try:
        response = _get_model().generate_content(prompt)
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())
    except Exception as e:
        return [{"question": "Error generating exercises", "answer": "", "hint": str(e), "concept_node_id": concept_node_id}]
