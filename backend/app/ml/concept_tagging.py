"""
CF1 — Concept tagging.

Phase 1: Gemini zero-shot tagging (free tier: gemini-1.5-flash).
Phase 2: swap _call_gemini for the fine-tuned BERT classifier.
"""

import json
import google.generativeai as genai
from app.config import get_settings
from app.graph.knowledge_graph import get_all_concept_ids, get_concept_display_names

settings = get_settings()
_model = None


def _get_model():
    global _model
    if _model is None:
        genai.configure(api_key=settings.google_api_key)
        _model = genai.GenerativeModel("gemini-2.5-flash")
    return _model


def tag_question(question_text: str, correct_answer: str | None, subject: str = "maths") -> dict:
    """
    Returns {"concept_node_id": str, "confidence": float, "needs_review": bool}.
    Confidence < 0.5 sets needs_review=True so the teacher can confirm.
    """
    concept_ids = get_all_concept_ids(subject)
    display_names = get_concept_display_names(subject)
    concept_list = "\n".join(f"- {cid}: {display_names[cid]}" for cid in concept_ids)

    prompt = f"""You are a curriculum expert tagging maths questions.

Given this question: "{question_text}"
{f'Correct answer: "{correct_answer}"' if correct_answer else ''}

Map it to exactly ONE concept from this list:
{concept_list}

Respond with valid JSON only (no markdown, no code fences):
{{"concept_node_id": "<id from list>", "confidence": <0.0-1.0>, "reasoning": "<one sentence>"}}"""

    try:
        response = _get_model().generate_content(prompt)
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw.strip())
        confidence = float(result.get("confidence", 0.5))
        return {
            "concept_node_id": result.get("concept_node_id", concept_ids[0]),
            "confidence": confidence,
            "needs_review": confidence < 0.5,
        }
    except Exception as e:
        return {"concept_node_id": concept_ids[0], "confidence": 0.0, "needs_review": True, "error": str(e)}


def tag_questions_batch(questions: list[dict], subject: str = "maths") -> list[dict]:
    return [tag_question(q["question_text"], q.get("correct_answer"), subject) for q in questions]


def split_pdf_into_questions(text: str) -> list[dict]:
    """Use Gemini to extract individual questions from raw PDF text."""
    prompt = f"""Extract the individual exam/assignment questions from this text.
Return ONLY a JSON array (no markdown, no code fences). Each item must have a "question_text" field.
Exclude headers, instructions, student names, page numbers, and scoring rubrics.
Only include the actual questions that students must answer.

Text:
{text[:5000]}

JSON array:"""

    response = _get_model().generate_content(prompt)
    raw = response.text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())
