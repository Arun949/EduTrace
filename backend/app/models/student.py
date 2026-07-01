import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Class(Base):
    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    teacher_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    subject: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    teacher = relationship("User", back_populates="classes", foreign_keys=[teacher_id])
    students = relationship("Student", back_populates="class_")
    assignments = relationship("Assignment", back_populates="class_")


class Student(Base):
    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    class_id: Mapped[str] = mapped_column(String, ForeignKey("classes.id"), nullable=False)
    student_code: Mapped[str] = mapped_column(String, unique=True, nullable=False, default=lambda: str(uuid.uuid4())[:8].upper())
    name: Mapped[str] = mapped_column(String, nullable=False)
    parent_email: Mapped[str] = mapped_column(String, nullable=True)

    class_ = relationship("Class", back_populates="students")
    responses = relationship("StudentResponse", back_populates="student")
    gap_profiles = relationship("GapProfile", back_populates="student")
    interventions = relationship("Intervention", back_populates="student")
    parent_reports = relationship("ParentReport", back_populates="student")
    parent_links = relationship("ParentLink", back_populates="student")


class ParentLink(Base):
    __tablename__ = "parent_links"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    parent_user_id: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=False)
    student_id: Mapped[str] = mapped_column(String, ForeignKey("students.id"), nullable=False)
    invited_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    accepted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    parent_user = relationship("User", back_populates="parent_links", foreign_keys=[parent_user_id])
    student = relationship("Student", back_populates="parent_links")
