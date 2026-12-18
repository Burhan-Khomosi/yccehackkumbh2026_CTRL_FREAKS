import datetime as dt
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, in_list

SKILL_LEVELS = ("BEGINNER", "INTERMEDIATE", "ADVANCED")
PLACEMENT_STATUSES = ("APPLIED", "SHORTLISTED", "OFFERED", "JOINED", "REJECTED")
GROWTH_PLAN_STATUSES = ("DRAFT", "ACTIVE", "COMPLETED")


class Skill(Base):
    __tablename__ = "skills"
    __table_args__ = (
        CheckConstraint(in_list("level", SKILL_LEVELS), name="level_valid"),
        UniqueConstraint("student_id", "name", name="uq_skills_student_id_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    level: Mapped[str] = mapped_column(String(12), nullable=False)


class Certification(Base):
    __tablename__ = "certifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    issuer: Mapped[str] = mapped_column(String(120), nullable=False)
    issued_on: Mapped[dt.date | None] = mapped_column(Date)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(300))


class Hackathon(Base):
    __tablename__ = "hackathons"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    result: Mapped[str | None] = mapped_column(String(80))


class Internship(Base):
    __tablename__ = "internships"
    __table_args__ = (CheckConstraint("to_date >= from_date", name="dates_ordered"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    company: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(120), nullable=False)
    from_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    to_date: Mapped[dt.date] = mapped_column(Date, nullable=False)


class PlacementRecord(Base):
    __tablename__ = "placement_records"
    __table_args__ = (
        CheckConstraint(in_list("status", PLACEMENT_STATUSES), name="status_valid"),
        CheckConstraint("package IS NULL OR package >= 0", name="package_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True, nullable=False)
    company: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False)
    package: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))  # lakhs per annum


class Club(Base):
    __tablename__ = "clubs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)


class ClubMembership(Base):
    __tablename__ = "club_memberships"
    __table_args__ = (
        CheckConstraint("credits >= 0", name="credits_non_negative"),
        UniqueConstraint("student_id", "club_id", name="uq_club_memberships_student_id_club_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    club_id: Mapped[int] = mapped_column(ForeignKey("clubs.id"), index=True, nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))


class GrowthPlan(Base):
    __tablename__ = "growth_plans"
    __table_args__ = (
        CheckConstraint("semester BETWEEN 1 AND 8", name="semester_range"),
        CheckConstraint(in_list("status", GROWTH_PLAN_STATUSES), name="status_valid"),
        UniqueConstraint("student_id", "semester", name="uq_growth_plans_student_id_semester"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    goals_json: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(String(12), nullable=False, server_default=text("'DRAFT'"))
