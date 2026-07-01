import uuid
from datetime import datetime, date
from sqlalchemy import String, ForeignKey, DateTime, Date, Text, Enum, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ParentReport(Base):
    __tablename__ = "parent_reports"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id: Mapped[str] = mapped_column(String, ForeignKey("students.id"), nullable=False)
    week_of: Mapped[date] = mapped_column(Date, nullable=False)
    content_json: Mapped[dict] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(Enum("draft", "approved", "sent", name="report_status"), default="draft")
    approved_by: Mapped[str] = mapped_column(String, ForeignKey("users.id"), nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = relationship("Student", back_populates="parent_reports")
    approver = relationship("User", foreign_keys=[approved_by])
