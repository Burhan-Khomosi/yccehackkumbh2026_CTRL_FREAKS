import datetime as dt
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, in_list

DAYS = ("MON", "TUE", "WED", "THU", "FRI")
ROOM_TYPES = ("CLASSROOM", "LAB", "SEMINAR")
EXAM_TYPES = ("INTERNAL", "EXTERNAL")


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("semester BETWEEN 1 AND 8", name="semester_range"),
        CheckConstraint("credits BETWEEN 1 AND 6", name="credits_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"), index=True, nullable=False)
    semester: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    faculty_id: Mapped[int | None] = mapped_column(ForeignKey("faculty.id"), index=True)


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint(in_list("type", ROOM_TYPES), name="type_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(12), nullable=False, server_default=text("'CLASSROOM'"))


class Timeslot(Base):
    __tablename__ = "timeslots"
    __table_args__ = (
        CheckConstraint(in_list("day", DAYS), name="day_valid"),
        CheckConstraint("period BETWEEN 1 AND 8", name="period_range"),
        UniqueConstraint("day", "period", name="uq_timeslots_day_period"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[str] = mapped_column(String(3), nullable=False)
    period: Mapped[int] = mapped_column(Integer, nullable=False)


class TimetableEntry(Base):
    """One scheduled class. The three unique constraints are a database-level safety net for the
    hard rules (room, faculty and student-group clashes). They are DEFERRABLE so a repair can
    swap entries inside one transaction; they are checked at COMMIT.
    """

    __tablename__ = "timetable_entries"
    __table_args__ = (
        UniqueConstraint(
            "room_id", "timeslot_id", name="uq_timetable_entries_room_id_timeslot_id",
            deferrable=True, initially="DEFERRED",
        ),
        UniqueConstraint(
            "faculty_id", "timeslot_id", name="uq_timetable_entries_faculty_id_timeslot_id",
            deferrable=True, initially="DEFERRED",
        ),
        UniqueConstraint(
            "student_group", "timeslot_id", name="uq_timetable_entries_student_group_timeslot_id",
            deferrable=True, initially="DEFERRED",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True, nullable=False)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculty.id"), nullable=False)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), nullable=False)
    timeslot_id: Mapped[int] = mapped_column(ForeignKey("timeslots.id"), index=True, nullable=False)
    # e.g. "CSE-S5-A" = department code, semester, section
    student_group: Mapped[str] = mapped_column(String(30), nullable=False)


class Disruption(Base):
    """A reported outage of one room or one faculty member for one or more timeslots."""

    __tablename__ = "disruptions"
    __table_args__ = (
        CheckConstraint(in_list("kind", ("ROOM", "FACULTY")), name="kind_valid"),
        CheckConstraint(
            "(kind = 'ROOM' AND room_id IS NOT NULL AND faculty_id IS NULL) OR "
            "(kind = 'FACULTY' AND faculty_id IS NOT NULL AND room_id IS NULL)",
            name="target_matches_kind",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id"))
    faculty_id: Mapped[int | None] = mapped_column(ForeignKey("faculty.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DisruptionSlot(Base):
    __tablename__ = "disruption_slots"

    disruption_id: Mapped[int] = mapped_column(
        ForeignKey("disruptions.id", ondelete="CASCADE"), primary_key=True
    )
    timeslot_id: Mapped[int] = mapped_column(ForeignKey("timeslots.id"), primary_key=True)


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "date", name="uq_attendance_student_id_course_id_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True, nullable=False)
    date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    present: Mapped[bool] = mapped_column(Boolean, nullable=False)


class Mark(Base):
    """One exam score. The semester of a mark is the semester of its course."""

    __tablename__ = "marks"
    __table_args__ = (
        CheckConstraint(in_list("exam_type", EXAM_TYPES), name="exam_type_valid"),
        CheckConstraint("max_score > 0", name="max_score_positive"),
        CheckConstraint("score >= 0 AND score <= max_score", name="score_in_range"),
        UniqueConstraint(
            "student_id", "course_id", "exam_type", "exam_no",
            name="uq_marks_student_id_course_id_exam_type_exam_no",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True, nullable=False)
    exam_type: Mapped[str] = mapped_column(String(10), nullable=False)
    exam_no: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    max_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
