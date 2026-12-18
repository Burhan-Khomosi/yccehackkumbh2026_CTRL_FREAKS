import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_engine, get_db
from app.models import (
    AuditLog,
    Course,
    Department,
    Disruption,
    Faculty,
    RiskFlag,
    Room,
    Student,
    TimetableEntry,
)
from app.routers.schedule import _group_sizes
from app.security.dependencies import audit, require_roles
from app.services.scheduler import find_conflicts

router = APIRouter(prefix="/judge", tags=["judge"])

SEED_DIR = Path(__file__).resolve().parents[2] / "seed"


class InjectCohortIn(BaseModel):
    count: int = Field(default=20, ge=1, le=100)
    tag: str = Field(default="LIVE", min_length=1, max_length=6)


@router.get("/overview")
def judge_overview(db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))):
    students_total = db.scalar(select(func.count(Student.id))) or 0
    unassigned_students = db.scalar(select(func.count(Student.id)).where(Student.mentor_id.is_(None))) or 0
    faculty_rows = db.scalars(select(Faculty)).all()
    load_rows = dict(
        db.execute(
            select(Student.mentor_id, func.count(Student.id))
            .where(Student.mentor_id.is_not(None))
            .group_by(Student.mentor_id)
        ).all()
    )
    mentor_violations = sum(1 for f in faculty_rows if load_rows.get(f.id, 0) > f.mentor_capacity)

    tt_rows = db.execute(select(TimetableEntry, Course).join(Course, TimetableEntry.course_id == Course.id)).all()
    sizes = _group_sizes(db)
    rooms = [{"id": r.id, "capacity": r.capacity, "name": r.name} for r in db.scalars(select(Room)).all()]
    tt_entries = [
        {
            "id": e.id,
            "room_id": e.room_id,
            "faculty_id": e.faculty_id,
            "timeslot_id": e.timeslot_id,
            "student_group": e.student_group,
            "group_size": sizes.get(e.student_group, 1),
        }
        for e, _ in tt_rows
    ]
    tt_conflicts = find_conflicts(tt_entries, rooms) if tt_entries else []

    active_flags = db.scalars(select(RiskFlag).where(RiskFlag.resolved.is_(False))).all()
    by_student: dict[int, list[RiskFlag]] = {}
    for f in active_flags:
        by_student.setdefault(f.student_id, []).append(f)
    at_risk_students = sum(
        1
        for fs in by_student.values()
        if any(x.severity == "HIGH" for x in fs) or sum(x.severity == "MED" for x in fs) >= 2
    )

    disruptions_count = db.scalar(select(func.count(Disruption.id))) or 0
    audit_count = db.scalar(select(func.count(AuditLog.id))) or 0

    return {
        "students_total": students_total,
        "unassigned_students": unassigned_students,
        "mentor_capacity_violations": mentor_violations,
        "timetable_entries": len(tt_entries),
        "timetable_conflicts": len(tt_conflicts),
        "active_risk_flags": len(active_flags),
        "at_risk_students": at_risk_students,
        "disruptions_resolved": disruptions_count,
        "audit_entries": audit_count,
    }


@router.post("/inject-cohort")
def inject_cohort(
    body: InjectCohortIn, db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))
):
    if get_settings().app_env.lower() == "production":
        raise HTTPException(403, "Cohort injection is disabled in production")
    from seed.inject_cohort import run as run_inject

    try:
        gt = run_inject(get_engine(), count=body.count, tag=body.tag.upper())
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    audit(db, user, "JUDGE_INJECT_COHORT", "STUDENTS", gt["meta"]["student_count"])
    db.commit()
    return {
        "injected": gt["meta"]["student_count"],
        "expected_at_risk": gt["meta"]["at_risk_count"],
        "replaced_previous": gt["meta"]["replaced_previous_students"],
        "tag": gt["meta"]["tag"],
        "message": "Fresh cohort injected. Run POST /api/v1/risk/recompute to evaluate risk flags.",
    }


@router.get("/evaluate-ground-truth")
def evaluate_ground_truth(
    cohort: str = "seed", db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))
):
    path = SEED_DIR / ("ground_truth_injected.json" if cohort == "injected" else "ground_truth.json")
    if not path.exists():
        raise HTTPException(404, f"Ground truth file not found: {path.name}")
    gt = json.loads(path.read_text(encoding="utf-8"))
    expected = {s["roll_no"]: s["at_risk"] for s in gt["students"]}

    students = db.scalars(select(Student).where(Student.roll_no.in_(list(expected)))).all()
    id_by_roll = {s.roll_no: s.id for s in students}
    flags = (
        db.scalars(
            select(RiskFlag).where(RiskFlag.student_id.in_(list(id_by_roll.values())), RiskFlag.resolved.is_(False))
        ).all()
        if id_by_roll
        else []
    )
    by_sid: dict[int, list[RiskFlag]] = {}
    for f in flags:
        by_sid.setdefault(f.student_id, []).append(f)

    tp = fp = fn = tn = 0
    mismatches = []
    for roll_no, exp_risk in expected.items():
        sid = id_by_roll.get(roll_no)
        fs = by_sid.get(sid, []) if sid else []
        pred_risk = any(x.severity == "HIGH" for x in fs) or sum(x.severity == "MED" for x in fs) >= 2
        if exp_risk and pred_risk:
            tp += 1
        elif not exp_risk and pred_risk:
            fp += 1
            mismatches.append({"roll_no": roll_no, "expected": exp_risk, "predicted": pred_risk})
        elif exp_risk and not pred_risk:
            fn += 1
            mismatches.append({"roll_no": roll_no, "expected": exp_risk, "predicted": pred_risk})
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    return {
        "cohort": cohort,
        "evaluated": len(expected),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "mismatches": mismatches[:20],
    }
