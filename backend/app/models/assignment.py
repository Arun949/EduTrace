import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, Float, Text, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    class_id: Mapped[str] = mapped_column(String, ForeignKey("classes.id"), nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    subject: Mapped[str] = mapped_column(String, nullable=False, default="maths")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    source_type: Mapped[str] = mapped_column(Enum("typed", "photo", name="source_type"), default="typed")

    class_ = relationship("Class", back_populates="assignments")
    questions = relationship("AssignmentQuestion", back_populates="assignment", cascade="all, delete-orphan")


class AssignmentQuestion(Base):
    __tablename__ = "assignment_questions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    assignment_id: Mapped[str] = mapped_column(String, ForeignKey("assignments.id"), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    correct_answer: Mapped[str] = mapped_column(Text, nullable=True)
    concept_node_id: Mapped[str] = mapped_column(String, nullable=True)
    tagging_confidence: Mapped[float] = mapped_column(Float, nullable=True)
    needs_review: Mapped[bool] = mapped_column(default=False)

    assignment = relationship("Assignment", back_populates="questions")
    responses = relationship("StudentResponse", back_populates="question")


class StudentResponse(Base):
    __tablename__ = "student_responses"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    question_id: Mapped[str] = mapped_column(String, ForeignKey("assignment_questions.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(String, ForeignKey("students.id"), nullable=False)
    response_text: Mapped[str] = mapped_column(Text, nullable=True)
    ocr_confidence: Mapped[float] = mapped_column(Float, nullable=True)
    source_image_url: Mapped[str] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    question = relationship("AssignmentQuestion", back_populates="responses")
    student = relationship("Student", back_populates="responses")
