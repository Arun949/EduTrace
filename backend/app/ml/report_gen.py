"""
CF4 — Parent report generation.

Drafts a plain-language weekly report via Gemini (free tier).
Teacher must approve before status becomes 'sent'.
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


def generate_report(
    student_name: str,
    week_of: str,
    gap_profiles: list[dict],
    teacher_notes: str,
    subject: str = "maths",
) -> dict:
    """
    gap_profiles: list of {concept_node_id, status, root_cause_node_id, error_type}
    Returns {"summary": str, "what_understood": str, "what_struggled": str, "parent_actions": list[str]}
    """
    display_names = get_concept_display_names(subject)

    understood = [display_names.get(g["concept_node_id"], g["concept_node_id"]) for g in gap_profiles if g["status"] == "understood"]
    partial = [display_names.get(g["concept_node_id"], g["concept_node_id"]) for g in gap_profiles if g["status"] == "partial"]
    gaps = [display_names.get(g["concept_node_id"], g["concept_node_id"]) for g in gap_profiles if g["status"] == "gap"]
    root_causes = list({display_names.get(g["root_cause_node_id"], g["root_cause_node_id"]) for g in gap_profiles if g.get("root_cause_node_id")})

    prompt = f"""You are writing a warm, plain-language weekly progress report for a parent.
The child's name is {student_name}. Week of {week_of}.

Teacher's notes (use these words to frame the report):
{teacher_notes or "No additional notes."}

This week's assessment data:
- Understood well: {', '.join(understood) if understood else 'None recorded'}
- Partially understood: {', '.join(partial) if partial else 'None'}
- Gaps identified: {', '.join(gaps) if gaps else 'None'}
- Likely root cause(s): {', '.join(root_causes) if root_causes else 'Not identified'}

Write a short, warm, jargon-free report. Respond with valid JSON only (no markdown, no code fences):
{{
  "summary": "2-3 sentence overview of how the week went",
  "what_understood": "what the child demonstrated well",
  "what_struggled": "what the child found difficult and why",
  "parent_actions": ["specific actionable thing 1", "specific actionable thing 2", "specific actionable thing 3"]
}}

Rules:
- No educational jargon
- Parent actions must be concrete, at-home activities tied to the specific gap
- Keep each section to 2-4 sentences max"""

    try:
        response = _get_model().generate_content(prompt)
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())
    except Exception as e:
        return {
            "summary": f"Report generation encountered an error: {str(e)}",
            "what_understood": "",
            "what_struggled": "",
            "parent_actions": [],
        }
