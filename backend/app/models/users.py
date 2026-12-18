from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import ROLES, Base, in_list


class User(Base):
    """Login identity. Role is authoritative here (never taken from the client)."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(in_list("role", ROLES), name="role_valid"),
        CheckConstraint("role = 'ADMIN' OR department_id IS NOT NULL", name="dept_required_unless_admin"),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Faculty(Base):
    __tablename__ = "faculty"
    __table_args__ = (CheckConstraint("mentor_capacity >= 0 AND mentor_capacity <= 50", name="capacity_range"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True, nullable=False)
    mentor_capacity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("18"))


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("semester BETWEEN 1 AND 8", name="semester_range"),
        CheckConstraint("cgpa BETWEEN 0 AND 10", name="cgpa_range"),
        CheckConstraint("prev_cgpa BETWEEN 0 AND 10", name="prev_cgpa_range"),
        CheckConstraint("backlog_count >= 0", name="backlog_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    roll_no: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True, nullable=False)
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    section: Mapped[str] = mapped_column(String(2), nullable=False, server_default=text("'A'"))
    # CGPA after the last completed semester; NULL for first-semester students.
    cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    # CGPA after the semester before that (needed for the CGPA-dip rule); NULL if not applicable.
    prev_cgpa: Mapped[Decimal | None] = mapped_column(Numeric(4, 2))
    backlog_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    mentor_id: Mapped[int | None] = mapped_column(ForeignKey("faculty.id", ondelete="SET NULL"), index=True)
