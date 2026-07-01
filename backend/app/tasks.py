"""
Celery task queue — all ML-heavy operations run here so the API responds instantly.
"""

from celery import Celery
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "edutrace",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks"],
)
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]
celery_app.conf.timezone = "UTC"


# ── CF1: concept tagging ──────────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def tag_assignment_questions(self, assignment_id: str):
    """Tag all questions in an assignment with concept_node_ids."""
    try:
        from app.database import SessionLocal
        from app.models import AssignmentQuestion
        from app.ml.concept_tagging import tag_question

        db = SessionLocal()
        try:
            questions = db.query(AssignmentQuestion).filter(
                AssignmentQuestion.assignment_id == assignment_id
            ).all()
            for q in questions:
                if not q.concept_node_id:
                    result = tag_question(q.question_text, q.correct_answer)
                    q.concept_node_id = result["concept_node_id"]
                    q.tagging_confidence = result["confidence"]
                    q.needs_review = result["needs_review"]
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)


# ── CF1: OCR ─────────────────────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=10)
def run_ocr_on_response(self, response_id: str):
    """Run TrOCR on a student response image, update response_text."""
    try:
        from app.database import SessionLocal
        from app.models import StudentResponse
        from app.ml.ocr import run_ocr

        db = SessionLocal()
        try:
            resp = db.query(StudentResponse).filter(StudentResponse.id == response_id).first()
            if resp and resp.source_image_url:
                ocr_result = run_ocr(resp.source_image_url)
                resp.response_text = ocr_result["text"]
                resp.ocr_confidence = ocr_result["confidence"]
                db.commit()
                if not ocr_result["needs_review"]:
                    run_diagnosis_for_response.delay(response_id)
        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)


# ── CF2: diagnosis ────────────────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def run_diagnosis_for_response(self, response_id: str):
    """Diagnose a single student response and write a gap_profile row."""
    try:
        from datetime import date
        from app.database import SessionLocal
        from app.models import StudentResponse, AssignmentQuestion, GapProfile
        from app.ml.diagnosis import diagnose_response
        from app.ml.gnn import predict_root_cause, build_gap_vector

        db = SessionLocal()
        try:
            resp = db.query(StudentResponse).filter(StudentResponse.id == response_id).first()
            if not resp or not resp.response_text:
                return

            question = db.query(AssignmentQuestion).filter(
                AssignmentQuestion.id == resp.question_id
            ).first()
            if not question or not question.concept_node_id:
                return

            existing_gaps = db.query(GapProfile).filter(
                GapProfile.student_id == resp.student_id
            ).all()
            known_gaps = {gp.concept_node_id for gp in existing_gaps if gp.status in ("gap", "partial")}

            result = diagnose_response(
                question_text=question.question_text,
                correct_answer=question.correct_answer,
                student_response=resp.response_text,
                concept_node_id=question.concept_node_id,
                known_gaps=known_gaps,
            )

            # GNN override (Phase 2; returns None in Phase 1)
            gap_vector = build_gap_vector(existing_gaps)
            gnn_root = predict_root_cause(gap_vector, question.concept_node_id)
            root_cause = gnn_root or result["root_cause_node_id"]

            gap = GapProfile(
                student_id=resp.student_id,
                concept_node_id=question.concept_node_id,
                status=result["status"],
                root_cause_node_id=root_cause,
                confidence=result["confidence"],
                error_type=result.get("error_type"),
                week_of=date.today(),
            )
            db.add(gap)
            db.commit()

            # Trigger exercise generation if gap is significant
            if result["status"] == "gap" and result["confidence"] >= 0.65:
                generate_exercises_for_gap.delay(gap.id)

            # Trigger clustering update for the class
            assignment = question.assignment
            update_class_clusters.delay(assignment.class_id)

        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(bind=True, max_retries=2, default_retry_delay=5)
def run_diagnosis_for_assignment(self, assignment_id: str, student_id: str):
    """Diagnose all responses for a student on an assignment."""
    try:
        from app.database import SessionLocal
        from app.models import StudentResponse, AssignmentQuestion

        db = SessionLocal()
        try:
            questions = db.query(AssignmentQuestion).filter(
                AssignmentQuestion.assignment_id == assignment_id
            ).all()
            for q in questions:
                resp = db.query(StudentResponse).filter(
                    StudentResponse.question_id == q.id,
                    StudentResponse.student_id == student_id,
                ).first()
                if resp:
                    run_diagnosis_for_response.delay(resp.id)
        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)


# ── CF2: clustering ───────────────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=2, default_retry_delay=10)
def update_class_clusters(self, class_id: str):
    """Re-cluster all students in a class by their current gap profiles."""
    try:
        from app.database import SessionLocal
        from app.models import Student, GapProfile

        db = SessionLocal()
        try:
            students = db.query(Student).filter(Student.class_id == class_id).all()
            student_gap_profiles = {}
            for s in students:
                gaps = db.query(GapProfile).filter(GapProfile.student_id == s.id).all()
                student_gap_profiles[s.id] = {gp.concept_node_id: gp.status for gp in gaps}

            from app.ml.clustering import cluster_students
            cluster_map = cluster_students(student_gap_profiles)

            for s in students:
                latest_gaps = db.query(GapProfile).filter(
                    GapProfile.student_id == s.id
                ).order_by(GapProfile.created_at.desc()).all()
                for gp in latest_gaps:
                    gp.cluster_id = cluster_map.get(s.id, 0)
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)


# ── AF2: exercise generation ──────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=2, default_retry_delay=5)
def generate_exercises_for_gap(self, gap_profile_id: str):
    """Generate targeted exercises for a gap and store as an Intervention."""
    try:
        import json
        from app.database import SessionLocal
        from app.models import GapProfile, Intervention, Student

        db = SessionLocal()
        try:
            gap = db.query(GapProfile).filter(GapProfile.id == gap_profile_id).first()
            if not gap:
                return
            student = db.query(Student).filter(Student.id == gap.student_id).first()

            from app.ml.exercise_gen import generate_exercises
            exercises = generate_exercises(
                concept_node_id=gap.concept_node_id,
                error_type=gap.error_type,
                student_name=student.name if student else "Student",
            )

            intervention = Intervention(
                student_id=gap.student_id,
                gap_profile_id=gap.id,
                generated_exercise=json.dumps(exercises),
                status="pending",
            )
            db.add(intervention)
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)


# ── CF4: report generation ────────────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=2, default_retry_delay=10)
def generate_parent_report(self, student_id: str, week_of: str, teacher_notes: str = ""):
    """Draft a parent report for a student for the given week."""
    try:
        from app.database import SessionLocal
        from app.models import Student, GapProfile, ParentReport
        from app.ml.report_gen import generate_report

        db = SessionLocal()
        try:
            student = db.query(Student).filter(Student.id == student_id).first()
            if not student:
                return

            from datetime import date
            week = date.fromisoformat(week_of)
            gap_profiles = db.query(GapProfile).filter(
                GapProfile.student_id == student_id,
                GapProfile.week_of == week,
            ).all()

            gap_data = [
                {
                    "concept_node_id": gp.concept_node_id,
                    "status": gp.status,
                    "root_cause_node_id": gp.root_cause_node_id,
                    "error_type": gp.error_type,
                }
                for gp in gap_profiles
            ]

            content = generate_report(
                student_name=student.name,
                week_of=week_of,
                gap_profiles=gap_data,
                teacher_notes=teacher_notes,
            )

            existing = db.query(ParentReport).filter(
                ParentReport.student_id == student_id,
                ParentReport.week_of == week,
            ).first()

            if existing:
                existing.content_json = content
                existing.status = "draft"
            else:
                report = ParentReport(
                    student_id=student_id,
                    week_of=week,
                    content_json=content,
                    status="draft",
                )
                db.add(report)
            db.commit()
        finally:
            db.close()
    except Exception as exc:
        raise self.retry(exc=exc)
