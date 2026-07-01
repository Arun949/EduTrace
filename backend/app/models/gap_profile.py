import uuid
from datetime import datetime, date
from sqlalchemy import String, ForeignKey, DateTime, Date, Float, Text, Enum, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class GapProfile(Base):
    __tablename__ = "gap_profiles"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id: Mapped[str] = mapped_column(String, ForeignKey("students.id"), nullable=False)
    concept_node_id: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(Enum("understood", "partial", "gap", name="gap_status"), nullable=False)
    root_cause_node_id: Mapped[str] = mapped_column(String, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=True)
    error_type: Mapped[str] = mapped_column(String, nullable=True)
    week_of: Mapped[date] = mapped_column(Date, nullable=False)
    cluster_id: Mapped[int] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    student = relationship("Student", back_populates="gap_profiles")
    interventions = relationship("Intervention", back_populates="gap_profile")


class Intervention(Base):
    __tablename__ = "interventions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id: Mapped[str] = mapped_column(String, ForeignKey("students.id"), nullable=False)
    gap_profile_id: Mapped[str] = mapped_column(String, ForeignKey("gap_profiles.id"), nullable=False)
    generated_exercise: Mapped[str] = mapped_column(Text, nullable=True)
    teacher_notes: Mapped[str] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Enum("pending", "assigned", "completed", name="intervention_status"), default="pending")
    assigned_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    student = relationship("Student", back_populates="interventions")
    gap_profile = relationship("GapProfile", back_populates="interventions")
