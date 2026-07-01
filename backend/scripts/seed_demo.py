"""
Demo seed script — creates a realistic demo class for presentation.

Run inside the backend container:
    docker compose exec backend python scripts/seed_demo.py

Or locally (with DATABASE_URL set):
    python scripts/seed_demo.py

Creates:
  - Teacher account: demo@edutrace.app / demo1234
  - Class: "Year 8 Maths" with 7 students
  - 3 weeks of assignments + responses
  - Realistic gap profiles + cluster assignments
  - AI-generated exercises (as static demo data)
  - 2 approved parent reports
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import uuid
from datetime import date, timedelta, datetime

from passlib.context import CryptContext

from app.database import SessionLocal, engine, Base
from app.models import (
    User, Class, Student, ParentLink,
    Assignment, AssignmentQuestion, StudentResponse,
    GapProfile, Intervention, ParentReport,
)

Base.metadata.create_all(bind=engine)

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

db = SessionLocal()

# ── helpers ───────────────────────────────────────────────────────────────────

def uid(): return str(uuid.uuid4())
def uid8(): return str(uuid.uuid4())[:8].upper()

TODAY = date.today()
WEEK0 = TODAY - timedelta(weeks=3)
WEEK1 = TODAY - timedelta(weeks=2)
WEEK2 = TODAY - timedelta(weeks=1)


def get_or_create_teacher():
    teacher = db.query(User).filter(User.email == "demo@edutrace.app").first()
    if teacher:
        print("Teacher already exists — skipping user creation")
        return teacher
    teacher = User(
        id=uid(),
        email="demo@edutrace.app",
        name="Ms Sarah Chen",
        password_hash=pwd_ctx.hash("demo1234"),
        role="teacher",
    )
    db.add(teacher)
    db.commit()
    db.refresh(teacher)
    print(f"Created teacher: demo@edutrace.app / demo1234")
    return teacher


# ── concept nodes used in this demo ──────────────────────────────────────────

CONCEPTS = {
    "fractions_basic":      "Basic Fractions",
    "fractions_equiv":      "Equivalent Fractions",
    "fractions_add_sub":    "Adding & Subtracting Fractions",
    "fractions_multiply":   "Multiplying Fractions",
    "decimals_basic":       "Decimals",
    "percentages":          "Percentages",
    "ratio_proportion":     "Ratio & Proportion",
}

# ── student profiles: name, gap pattern, cluster ──────────────────────────────

STUDENTS = [
    {
        "name": "Ava Thompson",
        "gaps": {
            "fractions_basic":   "understood",
            "fractions_equiv":   "understood",
            "fractions_add_sub": "gap",
            "fractions_multiply":"gap",
            "percentages":       "partial",
        },
        "root_cause": "fractions_add_sub",
        "error_type": "sign_error",
        "cluster": 0,
    },
    {
        "name": "Ben Patel",
        "gaps": {
            "fractions_basic":   "understood",
            "fractions_equiv":   "gap",
            "fractions_add_sub": "gap",
            "fractions_multiply":"gap",
            "decimals_basic":    "partial",
        },
        "root_cause": "fractions_equiv",
        "error_type": "conceptual_error",
        "cluster": 0,
    },
    {
        "name": "Chloe Kim",
        "gaps": {
            "fractions_basic":   "understood",
            "fractions_equiv":   "understood",
            "fractions_add_sub": "understood",
            "fractions_multiply":"partial",
            "percentages":       "gap",
            "ratio_proportion":  "gap",
        },
        "root_cause": "percentages",
        "error_type": "procedural_error",
        "cluster": 1,
    },
    {
        "name": "Daniel Osei",
        "gaps": {
            "fractions_basic":   "understood",
            "fractions_equiv":   "understood",
            "fractions_add_sub": "gap",
            "fractions_multiply":"gap",
        },
        "root_cause": "fractions_add_sub",
        "error_type": "sign_error",
        "cluster": 0,
    },
    {
        "name": "Emma Nguyen",
        "gaps": {
            "fractions_basic":   "understood",
            "fractions_equiv":   "understood",
            "fractions_add_sub": "understood",
            "fractions_multiply":"understood",
            "percentages":       "gap",
            "ratio_proportion":  "gap",
        },
        "root_cause": "percentages",
        "error_type": "conceptual_error",
        "cluster": 1,
    },
    {
        "name": "Felix Johansson",
        "gaps": {
            "fractions_basic":   "gap",
            "fractions_equiv":   "gap",
            "fractions_add_sub": "gap",
            "decimals_basic":    "gap",
        },
        "root_cause": "fractions_basic",
        "error_type": "place_value_error",
        "cluster": 2,
    },
    {
        "name": "Grace Liu",
        "gaps": {
            "fractions_basic":   "understood",
            "fractions_equiv":   "understood",
            "fractions_add_sub": "understood",
            "fractions_multiply":"understood",
            "percentages":       "understood",
            "ratio_proportion":  "partial",
            "decimals_basic":    "understood",
        },
        "root_cause": None,
        "error_type": None,
        "cluster": 3,
    },
]

DEMO_EXERCISES = json.dumps([
    {"question": "Write 3/4 as an equivalent fraction with denominator 12.", "hint": "Multiply numerator and denominator by the same number."},
    {"question": "Calculate 1/3 + 2/5. Show all steps.", "hint": "Find a common denominator first."},
    {"question": "A pizza is cut into 8 slices. You eat 3. What fraction remains?", "hint": "Subtract the eaten fraction from the whole."},
])

REPORT_TEMPLATE = {
    "summary": "{name} has shown strong understanding of basic fractions but is struggling with adding and subtracting fractions with unlike denominators.",
    "what_understood": "Identifying fractions, comparing simple fractions, and recognising equivalent fractions with visual aids.",
    "what_struggled": "Finding common denominators independently, and applying this skill when adding fractions in multi-step problems.",
    "parent_actions": [
        "Practise finding lowest common multiples together using the times-tables chart.",
        "Use fraction strips or a fraction wall (printable online) to make equivalent fractions visual.",
        "Try the Khan Academy 'Adding fractions' exercises (free, 10 minutes per session).",
    ],
    "teacher_notes": "Strong verbal explanations — understanding is there, procedural fluency needs consolidation.",
}


def seed():
    teacher = get_or_create_teacher()

    existing_class = db.query(Class).filter(
        Class.teacher_id == teacher.id,
        Class.name == "Year 8 Maths",
    ).first()
    if existing_class:
        print("Demo class already exists — run with a clean DB to re-seed.")
        db.close()
        return

    # ── Class ──────────────────────────────────────────────────────────────────
    cls = Class(
        id=uid(),
        teacher_id=teacher.id,
        name="Year 8 Maths",
        subject="maths",
    )
    db.add(cls)
    db.flush()
    print(f"Created class: {cls.name} ({cls.id})")

    # ── Students ───────────────────────────────────────────────────────────────
    student_objs = []
    for sp in STUDENTS:
        s = Student(id=uid(), class_id=cls.id, name=sp["name"], student_code=uid8())
        db.add(s)
        db.flush()
        student_objs.append((s, sp))
        print(f"  Student: {s.name} (code: {s.student_code})")

    # ── 3 Assignments ──────────────────────────────────────────────────────────
    asgn_titles = [
        ("Week 1: Equivalent Fractions",   WEEK0),
        ("Week 2: Adding Fractions",       WEEK1),
        ("Week 3: Fractions & Percentages", WEEK2),
    ]
    assignment_objs = []
    for title, week in asgn_titles:
        a = Assignment(
            id=uid(),
            class_id=cls.id,
            title=title,
            subject="maths",
        )
        a.created_at = datetime.combine(week, datetime.min.time())
        db.add(a)
        db.flush()
        # 3 questions per assignment
        for concept in list(CONCEPTS.keys())[:3]:
            q = AssignmentQuestion(
                id=uid(),
                assignment_id=a.id,
                question_text=f"Demonstrate your understanding of {CONCEPTS[concept]}.",
                correct_answer="See mark scheme.",
                concept_node_id=concept,
                tagging_confidence=0.9,
                needs_review=False,
            )
            db.add(q)
        assignment_objs.append(a)
    db.flush()

    # ── Gap profiles ───────────────────────────────────────────────────────────
    for s, sp in student_objs:
        for week in [WEEK0, WEEK1, WEEK2]:
            for concept_id, status in sp["gaps"].items():
                # Simulate improvement: partial → understood, gap → partial over weeks
                adjusted = status
                if week == WEEK0 and status == "understood":
                    adjusted = "partial"
                elif week == WEEK1 and status == "gap":
                    adjusted = "gap"

                gp = GapProfile(
                    id=uid(),
                    student_id=s.id,
                    concept_node_id=concept_id,
                    status=adjusted,
                    root_cause_node_id=sp["root_cause"],
                    confidence=0.82,
                    error_type=sp["error_type"],
                    week_of=week,
                    cluster_id=sp["cluster"],
                )
                db.add(gp)
                db.flush()

                # Interventions for gap-status concepts (latest week only)
                if week == WEEK2 and adjusted == "gap":
                    iv = Intervention(
                        id=uid(),
                        student_id=s.id,
                        gap_profile_id=gp.id,
                        generated_exercise=DEMO_EXERCISES,
                        teacher_notes="",
                        status="pending",
                    )
                    db.add(iv)

    # ── Approved reports for first 2 students ─────────────────────────────────
    approved_count = 0
    for s, sp in student_objs[:2]:
        content = {k: v.replace("{name}", s.name) if isinstance(v, str) else v
                   for k, v in REPORT_TEMPLATE.items()}
        r = ParentReport(
            id=uid(),
            student_id=s.id,
            week_of=WEEK2,
            content_json=content,
            status="approved",
            approved_by=teacher.id,
        )
        db.add(r)
        approved_count += 1

    db.commit()
    print(f"\nSeed complete:")
    print(f"  {len(STUDENTS)} students, 3 assignments, gap profiles for 3 weeks")
    print(f"  {approved_count} approved reports")
    print(f"\nLogin: demo@edutrace.app / demo1234")


if __name__ == "__main__":
    seed()
    db.close()
