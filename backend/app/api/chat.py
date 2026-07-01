"""
AF3 — Contextual Assistant Chat API.

POST /chat — accepts a question and returns a RAG-grounded response.
            Scopes context to role (teacher = class data, parent = child only).
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Class, Student, GapProfile, ParentReport, ParentLink, Assignment, ChatLog
from app.api.auth import get_current_user
from app.models.user import User
from app.ml.chat_rag import answer_question
from app.graph.knowledge_graph import get_concept_display_names

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    question: str
    class_id: str | None = None  # for teacher context


@router.post("")
def chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    db_data = {}
    assignment_count = 0

    if current_user.role == "teacher":
        # Build teacher context
        if req.class_id:
            students = db.query(Student).filter(Student.class_id == req.class_id).all()
            display_names = get_concept_display_names("maths")
            summaries = []
            for s in students:
                gaps = db.query(GapProfile).filter(GapProfile.student_id == s.id).all()
                gap_names = [display_names.get(g.concept_node_id, g.concept_node_id) for g in gaps if g.status == "gap"]
                roots = list({display_names.get(g.root_cause_node_id, g.root_cause_node_id) for g in gaps if g.root_cause_node_id})
                summaries.append({"name": s.name, "gaps": gap_names, "root_causes": roots})
            db_data["student_summaries"] = summaries
            assignments = db.query(Assignment).filter(Assignment.class_id == req.class_id).all()
            assignment_count = len(assignments)
            db_data["recent_assignments"] = [
                {"title": a.title, "date": a.created_at.strftime("%Y-%m-%d"), "summary": f"{a.subject} assignment"}
                for a in assignments[-5:]
            ]

    elif current_user.role == "parent":
        # Strict scope: only linked child's data
        link = db.query(ParentLink).filter(ParentLink.parent_user_id == current_user.id).first()
        if link:
            student = db.query(Student).filter(Student.id == link.student_id).first()
            db_data["student_name"] = student.name if student else "your child"
            gaps = db.query(GapProfile).filter(GapProfile.student_id == link.student_id).order_by(GapProfile.created_at.desc()).limit(20).all()
            db_data["gap_profiles"] = [{"concept_node_id": g.concept_node_id, "status": g.status} for g in gaps]
            latest_report = db.query(ParentReport).filter(
                ParentReport.student_id == link.student_id,
                ParentReport.status.in_(["approved", "sent"]),
            ).order_by(ParentReport.week_of.desc()).first()
            if latest_report and latest_report.content_json:
                db_data["recent_report"] = latest_report.content_json.get("summary", "")

            # Assignment count for confidence flag
            from app.models import StudentResponse
            assignment_count = db.query(StudentResponse).filter(
                StudentResponse.student_id == link.student_id
            ).count()

    result = answer_question(
        question=req.question,
        role=current_user.role,
        db_data=db_data,
        assignment_count=assignment_count,
    )

    # Audit log
    log = ChatLog(
        user_id=current_user.id,
        question=req.question,
        retrieved_context=str(db_data)[:2000],
        response=result["response"],
        confidence_flag=result["confidence_flag"],
        category=result.get("category"),
    )
    db.add(log)
    db.commit()

    return result
