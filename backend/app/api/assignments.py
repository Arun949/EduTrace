"""
CF1 — Assignment ingestion API.
POST /assignments           — create assignment + questions, trigger concept tagging
POST /assignments/{id}/responses — submit student responses, trigger diagnosis
GET  /assignments/{id}/review    — list low-confidence items needing teacher review
PATCH /assignments/questions/{qid} — teacher corrects a concept tag
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional
import cloudinary
import cloudinary.uploader

from app.database import get_db
from app.models import Assignment, AssignmentQuestion, StudentResponse, Class
from app.api.auth import require_teacher, get_current_user
from app.models.user import User
from app.config import get_settings
from app.tasks import tag_assignment_questions, run_diagnosis_for_assignment, run_ocr_on_response

settings = get_settings()
router = APIRouter(prefix="/assignments", tags=["assignments"])

if settings.cloudinary_cloud_name:
    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
    )


class QuestionIn(BaseModel):
    question_text: str
    correct_answer: Optional[str] = None
    concept_node_id: Optional[str] = None      # pre-tagged from PDF parse flow
    tagging_confidence: Optional[float] = None


class AssignmentCreate(BaseModel):
    class_id: str
    title: str
    subject: str = "maths"
    questions: list[QuestionIn]


class ResponseIn(BaseModel):
    student_id: str
    responses: list[dict]  # [{question_id, response_text}]


class TagCorrection(BaseModel):
    concept_node_id: str


@router.post("")
def create_assignment(data: AssignmentCreate, db: Session = Depends(get_db), teacher: User = Depends(require_teacher)):
    class_ = db.query(Class).filter(Class.id == data.class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")

    assignment = Assignment(
        class_id=data.class_id,
        title=data.title,
        subject=data.subject,
        source_type="typed",
    )
    db.add(assignment)
    db.flush()

    has_untagged = False
    for q in data.questions:
        question = AssignmentQuestion(
            assignment_id=assignment.id,
            question_text=q.question_text,
            correct_answer=q.correct_answer,
            concept_node_id=q.concept_node_id,
            tagging_confidence=q.tagging_confidence if q.concept_node_id else None,
            needs_review=False if q.concept_node_id else None,
        )
        db.add(question)
        if not q.concept_node_id:
            has_untagged = True
    db.commit()
    db.refresh(assignment)

    # Only trigger background tagging for questions that weren't pre-tagged
    if has_untagged:
        tag_assignment_questions.delay(assignment.id)

    status = "live" if not has_untagged else "tagging_queued"
    return {"id": assignment.id, "title": assignment.title, "status": status}


@router.post("/parse-pdf")
async def parse_pdf_assignment(
    file: UploadFile = File(...),
    teacher: User = Depends(require_teacher),
):
    """
    CF1 Steps 1-4: Extract text from PDF → split into questions → auto-tag each.
    Returns tagged questions for teacher review before the assignment goes live.
    """
    import io
    try:
        import pdfplumber
    except ImportError:
        raise HTTPException(status_code=500, detail="pdfplumber not installed — rebuild the container")

    content = await file.read()
    text = ""
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not read PDF: {str(e)}")

    if not text.strip():
        raise HTTPException(status_code=400, detail="No text found in PDF — is it a scanned image?")

    from app.ml.concept_tagging import split_pdf_into_questions, tag_question

    try:
        raw_questions = split_pdf_into_questions(text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Question extraction failed: {str(e)}")

    results = []
    for q in raw_questions[:20]:  # cap at 20 questions per assignment
        try:
            tag = tag_question(q["question_text"], None)
        except Exception:
            tag = {"concept_node_id": None, "confidence": 0.0, "needs_review": True}
        results.append({
            "question_text": q["question_text"],
            "concept_node_id": tag.get("concept_node_id"),
            "tagging_confidence": tag.get("confidence", 0.0),
            "needs_review": tag.get("needs_review", True),
            "correct_answer": "",
        })

    return results


@router.post("/{assignment_id}/responses")
def submit_responses(
    assignment_id: str,
    data: ResponseIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    assignment = db.query(Assignment).filter(Assignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")

    for r in data.responses:
        question = db.query(AssignmentQuestion).filter(
            AssignmentQuestion.id == r["question_id"],
            AssignmentQuestion.assignment_id == assignment_id,
        ).first()
        if not question:
            continue
        existing = db.query(StudentResponse).filter(
            StudentResponse.question_id == r["question_id"],
            StudentResponse.student_id == data.student_id,
        ).first()
        if existing:
            existing.response_text = r["response_text"]
        else:
            resp = StudentResponse(
                question_id=r["question_id"],
                student_id=data.student_id,
                response_text=r["response_text"],
            )
            db.add(resp)
    db.commit()

    run_diagnosis_for_assignment.delay(assignment_id, data.student_id)
    return {"status": "submitted", "diagnosis_queued": True}


@router.post("/{assignment_id}/responses/photo")
async def submit_photo_response(
    assignment_id: str,
    student_id: str,
    question_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not settings.cloudinary_cloud_name:
        raise HTTPException(status_code=400, detail="Image uploads not configured")

    result = cloudinary.uploader.upload(file.file, folder="edutrace/responses")
    image_url = result["secure_url"]

    resp = StudentResponse(
        question_id=question_id,
        student_id=student_id,
        source_image_url=image_url,
    )
    db.add(resp)
    db.commit()
    db.refresh(resp)

    run_ocr_on_response.delay(resp.id)
    return {"id": resp.id, "image_url": image_url, "ocr_queued": True}


@router.get("/{assignment_id}/questions")
def get_questions(
    assignment_id: str,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    """All questions for an assignment — used when submitting student responses."""
    questions = db.query(AssignmentQuestion).filter(
        AssignmentQuestion.assignment_id == assignment_id,
    ).all()
    return [
        {
            "id": q.id,
            "question_text": q.question_text,
            "correct_answer": q.correct_answer,
            "concept_node_id": q.concept_node_id,
            "tagging_confidence": q.tagging_confidence,
            "needs_review": q.needs_review,
        }
        for q in questions
    ]


@router.get("/{assignment_id}/review")
def get_review_items(
    assignment_id: str,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    """Questions flagged for teacher tag review (low AI confidence)."""
    questions = db.query(AssignmentQuestion).filter(
        AssignmentQuestion.assignment_id == assignment_id,
        AssignmentQuestion.needs_review == True,
    ).all()
    return [
        {
            "id": q.id,
            "question_text": q.question_text,
            "concept_node_id": q.concept_node_id,
            "tagging_confidence": q.tagging_confidence,
        }
        for q in questions
    ]


@router.patch("/questions/{question_id}")
def correct_concept_tag(
    question_id: str,
    data: TagCorrection,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    question = db.query(AssignmentQuestion).filter(AssignmentQuestion.id == question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    question.concept_node_id = data.concept_node_id
    question.tagging_confidence = 1.0
    question.needs_review = False
    db.commit()
    return {"status": "updated"}


@router.get("")
def list_assignments(
    class_id: str,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    assignments = db.query(Assignment).join(Class).filter(
        Assignment.class_id == class_id,
        Class.teacher_id == teacher.id,
    ).order_by(Assignment.created_at.desc()).all()
    return [{"id": a.id, "title": a.title, "subject": a.subject, "created_at": a.created_at.isoformat()} for a in assignments]
