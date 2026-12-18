import datetime as dt

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import APPROVER_ROLES, Base, in_list

RISK_KINDS = ("ATTENDANCE", "MARKS", "CGPA", "BACKLOG")
SEVERITIES = ("LOW", "MED", "HIGH")
ACTION_PLAN_STATUSES = ("OPEN", "IN_PROGRESS", "DONE", "CANCELLED")
ESCALATION_STATUSES = ("OPEN", "ACKNOWLEDGED", "RESOLVED")


class MentorMeeting(Base):
    __tablename__ = "mentor_meetings"

    id: Mapped[int] = mapped_column(primary_key=True)
    mentor_id: Mapped[int] = mapped_column(ForeignKey("faculty.id"), index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    action_items_json: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))


class ActionPlan(Base):
    __tablename__ = "action_plans"
    __table_args__ = (CheckConstraint(in_list("status", ACTION_PLAN_STATUSES), name="status_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    mentor_id: Mapped[int] = mapped_column(ForeignKey("faculty.id"), index=True, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    due_date: Mapped[dt.date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default="OPEN")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RiskFlag(Base):
    """Early-warning flag. At most ONE active (unresolved) flag per student and kind, enforced by
    a partial unique index; resolved flags are kept as history.
    """

    __tablename__ = "risk_flags"
    __table_args__ = (
        CheckConstraint(in_list("kind", RISK_KINDS), name="kind_valid"),
        CheckConstraint(in_list("severity", SEVERITIES), name="severity_valid"),
        Index(
            "uq_risk_flags_active_student_kind", "student_id", "kind",
            unique=True, postgresql_where=text("NOT resolved"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(12), nullable=False)
    severity: Mapped[str] = mapped_column(String(4), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    resolved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))


class Escalation(Base):
    __tablename__ = "escalations"
    __table_args__ = (
        CheckConstraint(in_list("from_role", APPROVER_ROLES), name="from_role_valid"),
        CheckConstraint(in_list("to_role", APPROVER_ROLES), name="to_role_valid"),
        CheckConstraint("from_role <> to_role", name="roles_differ"),
        CheckConstraint(in_list("status", ESCALATION_STATUSES), name="status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    from_role: Mapped[str] = mapped_column(String(10), nullable=False)
    to_role: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default=text("'OPEN'"))
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
