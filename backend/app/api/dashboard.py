"""
CF3 — Teacher Dashboard API.

GET /dashboard/classes           — list teacher's classes
POST /dashboard/classes          — create a class + seed students
GET /dashboard/classes/{id}/heatmap  — gap matrix for all students × concepts
GET /dashboard/students/{id}     — full gap profile for one student
GET /dashboard/classes/{id}/clusters — students grouped by shared root cause
POST /dashboard/students/{id}/interventions — assign teacher notes to an intervention
"""

from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from collections import defaultdict
from typing import Optional

from app.database import get_db
from app.models import Class, Student, GapProfile, Intervention, ParentReport
from app.models.student import ParentLink
from app.api.auth import require_teacher
from app.models.user import User
from app.graph.knowledge_graph import get_concept_display_names, get_all_concept_ids
from app.tasks import generate_parent_report

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class StudentIn(BaseModel):
    name: str
    parent_email: Optional[str] = None


class ClassCreate(BaseModel):
    name: str
    subject: str = "maths"
    students: list[StudentIn]


class InterventionNote(BaseModel):
    teacher_notes: str
    status: str = "assigned"


@router.get("/classes")
def list_classes(db: Session = Depends(get_db), teacher: User = Depends(require_teacher)):
    classes = db.query(Class).filter(Class.teacher_id == teacher.id).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "subject": c.subject,
            "student_count": len(c.students),
        }
        for c in classes
    ]


@router.post("/classes")
def create_class(data: ClassCreate, db: Session = Depends(get_db), teacher: User = Depends(require_teacher)):
    from app.ml.email_service import send_parent_invite
    class_ = Class(teacher_id=teacher.id, name=data.name, subject=data.subject)
    db.add(class_)
    db.flush()
    created_students = []
    for s in data.students:
        student = Student(class_id=class_.id, name=s.name, parent_email=s.parent_email or None)
        db.add(student)
        db.flush()
        created_students.append(student)
    db.commit()
    # Send invite emails after commit so student_codes are persisted
    for student in created_students:
        if student.parent_email:
            send_parent_invite(
                parent_email=student.parent_email,
                student_name=student.name,
                student_code=student.student_code,
                teacher_name=teacher.name,
            )
    db.refresh(class_)
    return {"id": class_.id, "name": class_.name, "student_count": len(data.students)}


@router.post("/classes/{class_id}/students")
def add_student(
    class_id: str,
    data: StudentIn,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    """Add a single student to an existing class and optionally send a parent invite."""
    from app.ml.email_service import send_parent_invite
    class_ = db.query(Class).filter(Class.id == class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    student = Student(class_id=class_id, name=data.name, parent_email=data.parent_email or None)
    db.add(student)
    db.commit()
    db.refresh(student)
    invite_sent = False
    if student.parent_email:
        invite_sent = send_parent_invite(
            parent_email=student.parent_email,
            student_name=student.name,
            student_code=student.student_code,
            teacher_name=teacher.name,
        )
    return {
        "id": student.id,
        "name": student.name,
        "student_code": student.student_code,
        "parent_email": student.parent_email,
        "invite_sent": invite_sent,
    }


@router.post("/students/{student_id}/resend-invite")
def resend_invite(
    student_id: str,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    """Re-send (or display) the invite for a student."""
    from app.ml.email_service import send_parent_invite
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    class_ = db.query(Class).filter(Class.id == student.class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=403, detail="Not your student")
    if not student.parent_email:
        raise HTTPException(status_code=400, detail="No parent email on record")
    sent = send_parent_invite(
        parent_email=student.parent_email,
        student_name=student.name,
        student_code=student.student_code,
        teacher_name=teacher.name,
    )
    return {"sent": sent, "student_code": student.student_code, "parent_email": student.parent_email}


@router.get("/classes/{class_id}/heatmap")
def class_heatmap(class_id: str, db: Session = Depends(get_db), teacher: User = Depends(require_teacher)):
    """Returns {students: [...], concepts: [...], matrix: {student_id: {concept_id: status}}}"""
    class_ = db.query(Class).filter(Class.id == class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")

    students = db.query(Student).filter(Student.class_id == class_id).all()
    display_names = get_concept_display_names(class_.subject)
    concept_ids = get_all_concept_ids(class_.subject)

    # Get latest gap profile per student per concept
    matrix = {s.id: {} for s in students}
    for s in students:
        gaps = db.query(GapProfile).filter(GapProfile.student_id == s.id).order_by(GapProfile.created_at.desc()).all()
        seen = set()
        for g in gaps:
            if g.concept_node_id not in seen:
                matrix[s.id][g.concept_node_id] = g.status
                seen.add(g.concept_node_id)

    return {
        "students": [{"id": s.id, "name": s.name} for s in students],
        "concepts": [{"id": cid, "display_name": display_names[cid]} for cid in concept_ids],
        "matrix": matrix,
    }


@router.get("/classes/{class_id}/clusters")
def class_clusters(class_id: str, db: Session = Depends(get_db), teacher: User = Depends(require_teacher)):
    """Groups students by cluster_id and their shared root causes."""
    class_ = db.query(Class).filter(Class.id == class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")

    students = db.query(Student).filter(Student.class_id == class_id).all()
    display_names = get_concept_display_names(class_.subject)

    clusters: dict[int, dict] = defaultdict(lambda: {"students": [], "root_causes": set()})
    for s in students:
        gaps = db.query(GapProfile).filter(GapProfile.student_id == s.id).order_by(GapProfile.created_at.desc()).all()
        cluster_id = gaps[0].cluster_id if gaps and gaps[0].cluster_id is not None else -1
        clusters[cluster_id]["students"].append({"id": s.id, "name": s.name})
        for g in gaps:
            if g.root_cause_node_id:
                clusters[cluster_id]["root_causes"].add(
                    display_names.get(g.root_cause_node_id, g.root_cause_node_id)
                )

    return [
        {
            "cluster_id": cid,
            "student_count": len(info["students"]),
            "students": info["students"],
            "shared_root_causes": list(info["root_causes"]),
        }
        for cid, info in clusters.items()
    ]


@router.get("/students/{student_id}")
def student_detail(student_id: str, db: Session = Depends(get_db), teacher: User = Depends(require_teacher)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    class_ = db.query(Class).filter(Class.id == student.class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=403, detail="Not your student")

    display_names = get_concept_display_names(class_.subject)
    gaps = db.query(GapProfile).filter(GapProfile.student_id == student_id).order_by(GapProfile.created_at.desc()).all()
    interventions = db.query(Intervention).filter(Intervention.student_id == student_id).all()

    # AF1: trend — last 4 weeks per concept
    weeks_back = 4
    trend = defaultdict(list)
    for i in range(weeks_back, 0, -1):
        week = date.today() - timedelta(weeks=i)
        for g in gaps:
            if g.week_of == week:
                trend[g.concept_node_id].append({"week": week.isoformat(), "status": g.status})

    # Latest gap per concept
    latest = {}
    seen = set()
    for g in gaps:
        if g.concept_node_id not in seen:
            latest[g.concept_node_id] = {
                "status": g.status,
                "root_cause": display_names.get(g.root_cause_node_id, g.root_cause_node_id) if g.root_cause_node_id else None,
                "confidence": g.confidence,
                "error_type": g.error_type,
                "display_name": display_names.get(g.concept_node_id, g.concept_node_id),
            }
            seen.add(g.concept_node_id)

    # Early warning: gap status unchanged for 2+ consecutive weeks
    early_warnings = []
    for cid, history in trend.items():
        if len(history) >= 2 and all(h["status"] == "gap" for h in history[-2:]):
            early_warnings.append(display_names.get(cid, cid))

    parent_link = db.query(ParentLink).filter(ParentLink.student_id == student_id).first()
    return {
        "student": {
            "id": student.id,
            "name": student.name,
            "student_code": student.student_code,
            "parent_email": student.parent_email,
            "parent_linked": parent_link is not None,
        },
        "gap_profiles": latest,
        "trend": dict(trend),
        "early_warnings": early_warnings,
        "interventions": [
            {
                "id": i.id,
                "gap_profile_id": i.gap_profile_id,
                "generated_exercise": i.generated_exercise,
                "teacher_notes": i.teacher_notes,
                "status": i.status,
            }
            for i in interventions
        ],
    }


@router.post("/students/{student_id}/interventions/{intervention_id}")
def update_intervention(
    student_id: str,
    intervention_id: str,
    data: InterventionNote,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    intervention = db.query(Intervention).filter(
        Intervention.id == intervention_id,
        Intervention.student_id == student_id,
    ).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")
    intervention.teacher_notes = data.teacher_notes
    intervention.status = data.status
    db.commit()
    return {"status": "updated"}


@router.post("/classes/{class_id}/clusters/{cluster_id}/assign-exercises")
def assign_cluster_exercises(
    class_id: str,
    cluster_id: int,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    """Trigger exercise generation for every gap-status profile in a cluster."""
    class_ = db.query(Class).filter(Class.id == class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")

    from app.tasks import generate_exercises_for_gap

    students = db.query(Student).filter(Student.class_id == class_id).all()
    queued = 0
    for student in students:
        gaps = (
            db.query(GapProfile)
            .filter(GapProfile.student_id == student.id, GapProfile.cluster_id == cluster_id)
            .order_by(GapProfile.created_at.desc())
            .all()
        )
        seen_concepts = set()
        for gap in gaps:
            if gap.concept_node_id in seen_concepts:
                continue
            seen_concepts.add(gap.concept_node_id)
            if gap.status == "gap":
                generate_exercises_for_gap.delay(gap.id)
                queued += 1

    return {"queued": queued, "cluster_id": cluster_id}


@router.post("/students/{student_id}/reports/generate")
def request_report(
    student_id: str,
    teacher_notes: str = "",
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    class_ = db.query(Class).filter(Class.id == student.class_id, Class.teacher_id == teacher.id).first()
    if not class_:
        raise HTTPException(status_code=403, detail="Not your student")

    week_of = date.today().isoformat()
    generate_parent_report.delay(student_id, week_of, teacher_notes)
    return {"status": "report_generation_queued", "week_of": week_of}
