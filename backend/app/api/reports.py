"""
CF4 — Parent Report API.

GET  /reports                    — teacher: list all draft/approved reports for their classes
GET  /reports/{id}               — teacher or linked parent: view a report
PATCH /reports/{id}/approve      — teacher: approve a draft report
GET  /reports/parent/my          — parent: view all reports for their linked child
"""

from datetime import datetime
from io import BytesIO
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.database import get_db
from app.models import ParentReport, Student, Class, ParentLink
from app.api.auth import require_teacher, require_parent, get_current_user
from app.models.user import User

router = APIRouter(prefix="/reports", tags=["reports"])


class ApprovalIn(BaseModel):
    teacher_notes: Optional[str] = None


@router.get("")
def list_reports(
    class_id: Optional[str] = None,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    query = (
        db.query(ParentReport)
        .join(Student, ParentReport.student_id == Student.id)
        .join(Class, Student.class_id == Class.id)
        .filter(Class.teacher_id == teacher.id)
    )
    if class_id:
        query = query.filter(Class.id == class_id)
    reports = query.order_by(ParentReport.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "week_of": r.week_of.isoformat(),
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


@router.get("/parent/my")
def parent_reports(
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    """Parent sees only approved/sent reports for their linked child."""
    link = db.query(ParentLink).filter(ParentLink.parent_user_id == parent.id).first()
    if not link:
        raise HTTPException(status_code=404, detail="No student linked to your account")
    reports = (
        db.query(ParentReport)
        .filter(
            ParentReport.student_id == link.student_id,
            ParentReport.status.in_(["approved", "sent"]),
        )
        .order_by(ParentReport.week_of.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "week_of": r.week_of.isoformat(),
            "status": r.status,
            "content": r.content_json,
        }
        for r in reports
    ]


@router.get("/{report_id}")
def get_report(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = db.query(ParentReport).filter(ParentReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    if current_user.role == "teacher":
        student = db.query(Student).filter(Student.id == report.student_id).first()
        class_ = db.query(Class).filter(
            Class.id == student.class_id,
            Class.teacher_id == current_user.id,
        ).first()
        if not class_:
            raise HTTPException(status_code=403, detail="Not your student")
    elif current_user.role == "parent":
        link = db.query(ParentLink).filter(
            ParentLink.parent_user_id == current_user.id,
            ParentLink.student_id == report.student_id,
        ).first()
        if not link:
            raise HTTPException(status_code=403, detail="Not your child's report")
        if report.status == "draft":
            raise HTTPException(status_code=403, detail="Report not yet approved")

    return {
        "id": report.id,
        "student_id": report.student_id,
        "week_of": report.week_of.isoformat(),
        "status": report.status,
        "content": report.content_json,
        "created_at": report.created_at.isoformat(),
    }


@router.patch("/{report_id}/approve")
def approve_report(
    report_id: str,
    data: ApprovalIn,
    db: Session = Depends(get_db),
    teacher: User = Depends(require_teacher),
):
    report = db.query(ParentReport).filter(ParentReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    student = db.query(Student).filter(Student.id == report.student_id).first()
    class_ = db.query(Class).filter(
        Class.id == student.class_id,
        Class.teacher_id == teacher.id,
    ).first()
    if not class_:
        raise HTTPException(status_code=403, detail="Not your student")

    if report.status == "approved":
        raise HTTPException(status_code=400, detail="Already approved")

    if data.teacher_notes and report.content_json:
        report.content_json = {**report.content_json, "teacher_notes": data.teacher_notes}

    report.status = "approved"
    report.approved_by = teacher.id
    db.commit()
    return {"status": "approved", "report_id": report_id}


@router.get("/{report_id}/pdf")
def download_report_pdf(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate and stream a PDF of an approved/sent report."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.lib.units import cm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, HRFlowable

    report = db.query(ParentReport).filter(ParentReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    if report.status == "draft":
        raise HTTPException(status_code=403, detail="Report not yet approved")

    if current_user.role == "parent":
        link = db.query(ParentLink).filter(
            ParentLink.parent_user_id == current_user.id,
            ParentLink.student_id == report.student_id,
        ).first()
        if not link:
            raise HTTPException(status_code=403, detail="Not your child's report")

    student = db.query(Student).filter(Student.id == report.student_id).first()
    content = report.content_json or {}

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=2.5 * cm, leftMargin=2.5 * cm,
        topMargin=2.5 * cm, bottomMargin=2.5 * cm,
    )

    styles = getSampleStyleSheet()
    indigo = HexColor('#4F46E5')
    gray = HexColor('#6B7280')
    light = HexColor('#EEF2FF')

    title_s = ParagraphStyle('T', parent=styles['Title'], textColor=indigo, fontSize=22, spaceAfter=4, leading=28)
    sub_s = ParagraphStyle('S', parent=styles['Normal'], textColor=gray, fontSize=11, spaceAfter=18)
    heading_s = ParagraphStyle('H', parent=styles['Normal'], textColor=indigo, fontSize=13, fontName='Helvetica-Bold', spaceBefore=16, spaceAfter=6)
    body_s = ParagraphStyle('B', parent=styles['Normal'], fontSize=11, leading=17, spaceAfter=6)
    bullet_s = ParagraphStyle('Bl', parent=styles['Normal'], fontSize=11, leading=17, leftIndent=16)
    footer_s = ParagraphStyle('F', parent=styles['Normal'], textColor=gray, fontSize=9, spaceBefore=20)

    story = [
        Paragraph("EduTrace Weekly Progress Report", title_s),
        Paragraph(
            f"Student: <b>{student.name if student else 'Unknown'}</b> &nbsp;·&nbsp; "
            f"Week of {report.week_of.strftime('%d %B %Y')}",
            sub_s,
        ),
        HRFlowable(width="100%", thickness=1, color=indigo, spaceAfter=16),
    ]

    sections = [
        ("Overview", content.get("summary")),
        ("What went well", content.get("what_understood")),
        ("Where to focus", content.get("what_struggled")),
    ]
    for heading, text in sections:
        if text:
            story += [Paragraph(heading, heading_s), Paragraph(text, body_s)]

    actions = content.get("parent_actions", [])
    if actions:
        story.append(Paragraph("Actions for home this week", heading_s))
        items = [ListItem(Paragraph(a, bullet_s), bulletColor=indigo, leftIndent=12) for a in actions]
        story.append(ListFlowable(items, bulletType='bullet', start='•', leftIndent=8))

    if content.get("teacher_notes"):
        story += [
            Spacer(1, 10),
            Paragraph("Teacher's notes", heading_s),
            Paragraph(content["teacher_notes"], body_s),
        ]

    story.append(Paragraph(
        f"Generated by EduTrace · {report.week_of.strftime('%B %Y')} · Approved by teacher",
        footer_s,
    ))

    doc.build(story)
    buffer.seek(0)

    name = (student.name or "Student").replace(" ", "_")
    filename = f"EduTrace_{name}_{report.week_of.strftime('%Y-%m-%d')}.pdf"
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=\"{filename}\""},
    )


@router.post("/parent/link")
def link_student(
    student_code: str,
    db: Session = Depends(get_db),
    parent: User = Depends(require_parent),
):
    """Parent links to their child using the student_code from the teacher."""
    student = db.query(Student).filter(Student.student_code == student_code).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student code not found")
    existing = db.query(ParentLink).filter(
        ParentLink.parent_user_id == parent.id,
        ParentLink.student_id == student.id,
    ).first()
    if existing:
        return {"status": "already_linked", "student_name": student.name}

    link = ParentLink(
        parent_user_id=parent.id,
        student_id=student.id,
        accepted_at=datetime.utcnow(),
    )
    db.add(link)
    db.commit()
    return {"status": "linked", "student_name": student.name}
