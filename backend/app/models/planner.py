from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AcademicPlannerItem(Base):
    __tablename__ = "academic_planner_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), index=True)
    student_group: Mapped[str | None] = mapped_column(String(64), index=True)
    course_code: Mapped[str | None] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(24), index=True)  # ASSIGNMENT | EXAM | EXTRA_CLASS | REMINDER
    title: Mapped[str] = mapped_column(String(180))
    notes: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    room_name: Mapped[str | None] = mapped_column(String(64))
    timeslot_label: Mapped[str | None] = mapped_column(String(64))
    priority: Mapped[str] = mapped_column(String(16), default="MEDIUM")  # LOW | MEDIUM | HIGH
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    remind_before_hours: Mapped[int] = mapped_column(Integer, default=24)
    conflict_warning: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())