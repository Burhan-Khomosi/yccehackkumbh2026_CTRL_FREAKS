import datetime as dt

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import APPROVER_ROLES, Base, in_list

REQUEST_TYPES = ("LEAVE", "MEDICAL", "BONAFIDE", "NOC")
REQUEST_STATUSES = ("PENDING", "APPROVED", "REJECTED", "CANCELLED")
GRIEVANCE_STATUSES = ("OPEN", "IN_PROGRESS", "RESOLVED", "ESCALATED")


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        CheckConstraint(in_list("type", REQUEST_TYPES), name="type_valid"),
        CheckConstraint(in_list("status", REQUEST_STATUSES), name="status_valid"),
        CheckConstraint(in_list("current_approver_role", APPROVER_ROLES), name="approver_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default=text("'PENDING'"))
    current_approver_role: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    decided_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Grievance(Base):
    __tablename__ = "grievances"
    __table_args__ = (
        CheckConstraint(in_list("status", GRIEVANCE_STATUSES), name="status_valid"),
        CheckConstraint(in_list("assigned_role", APPROVER_ROLES), name="assigned_role_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="OPEN")
    sla_due_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    assigned_role: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
