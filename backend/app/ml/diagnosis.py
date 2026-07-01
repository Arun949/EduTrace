"""
CF2 — AI Diagnostic Engine.

Phase 1: Gemini zero-shot diagnosis + graph traversal root-cause.
Phase 2: fine-tuned BERT (maths) / RoBERTa (literacy) + GNN (see gnn.py).
"""

from __future__ import annotations
import json
import google.generativeai as genai
from app.config import get_settings
from app.graph.knowledge_graph import trace_root_cause, get_concept_display_names

settings = get_settings()
_model = None
GAP_CONFIDENCE_THRESHOLD = 0.65


def _get_model():
    global _model
    if _model is None:
        genai.configure(api_key=settings.google_api_key)
        _model = genai.GenerativeModel("gemini-2.5-flash")
    return _model


def diagnose_response(
    question_text: str,
    correct_answer: str | None,
    student_response: str,
    concept_node_id: str,
    subject: str = "maths",
    known_gaps: set[str] | None = None,
) -> dict:
    """
    Returns:
      {
        "status": "understood" | "partial" | "gap",
        "error_type": str | None,
        "confidence": float,
        "root_cause_node_id": str | None,
      }
    """
    display_names = get_concept_display_names(subject)
    concept_name = display_names.get(concept_node_id, concept_node_id)

    prompt = f"""You are an expert maths teacher assessing a student's response.

Question: "{question_text}"
{f'Correct answer: "{correct_answer}"' if correct_answer else ''}
Student response: "{student_response}"
Concept being tested: {concept_name}

Assess the response and respond with valid JSON only (no markdown, no code fences):
{{
  "status": "understood",
  "error_type": "correct",
  "confidence": 0.9,
  "reasoning": "one sentence"
}}

status must be one of: understood, partial, gap
error_type must be one of: correct, procedural_slip, conceptual_misunderstanding, careless_error, incomplete

- "understood": response is correct or shows clear mastery
- "partial": some understanding but errors present
- "gap": significant misunderstanding or blank"""

    try:
        response = _get_model().generate_content(prompt)
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw.strip())
    except Exception:
        result = {"status": "gap", "error_type": "unknown", "confidence": 0.5}

    status = result.get("status", "gap")
    confidence = float(result.get("confidence", 0.5))
    error_type = result.get("error_type")

    root_cause = None
    if status in ("gap", "partial") and known_gaps is not None:
        gaps_including_current = known_gaps | {concept_node_id}
        root_cause = trace_root_cause(concept_node_id, gaps_including_current, subject)

    return {
        "status": status,
        "error_type": error_type,
        "confidence": confidence,
        "root_cause_node_id": root_cause,
    }


def diagnose_batch(responses: list[dict], known_gaps: set[str] | None = None) -> list[dict]:
    results = []
    current_gaps = set(known_gaps) if known_gaps else set()
    for r in responses:
        result = diagnose_response(
            question_text=r["question_text"],
            correct_answer=r.get("correct_answer"),
            student_response=r["student_response"],
            concept_node_id=r["concept_node_id"],
            subject=r.get("subject", "maths"),
            known_gaps=current_gaps,
        )
        if result["status"] in ("gap", "partial"):
            current_gaps.add(r["concept_node_id"])
        results.append(result)
    return results
