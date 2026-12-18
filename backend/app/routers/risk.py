import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Attendance, Course, Mark, RiskFlag, Student, User
from app.security.dependencies import audit, current_user, require_roles, student_scope
from app.services.risk import Thresholds, evaluate_student

router = APIRouter(prefix="/risk", tags=["risk"])
SPLIT = dt.date(2026, 10, 1)


def _attendance(db: Session, sid: int):
    rows = db.execute(select(Attendance.date, Attendance.present).where(Attendance.student_id == sid)).all()
    if not rows:
        return None, None, None
    p1 = [r.present for r in rows if r.date < SPLIT]
    p2 = [r.present for r in rows if r.date >= SPLIT]
    pct = 100 * sum(bool(r.present) for r in rows) / len(rows)
    p1pct = 100 * sum(p1) / len(p1) if p1 else None
    p2pct = 100 * sum(p2) / len(p2) if p2 else None
    return pct, p1pct, p2pct


def _marks(db: Session, sid: int, semester: int):
    if semester < 1:
        return None
    row = db.execute(
        select(func.sum(Mark.score), func.sum(Mark.max_score))
        .join(Course, Course.id == Mark.course_id)
        .where(Mark.student_id == sid, Course.semester == semester, Mark.exam_type == "INTERNAL")
    ).one()
    if not row[1]:
        return None
    return float(row[0]) * 100 / float(row[1])


@router.get("/flags")
def list_flags(db: Session = Depends(get_db), user=Depends(current_user)):
    q = (
        select(RiskFlag, Student, User)
        .join(Student, RiskFlag.student_id == Student.id)
        .join(User, Student.user_id == User.id)
        .where(RiskFlag.resolved.is_(False))
        .order_by(RiskFlag.severity.desc(), RiskFlag.student_id)
    )
    if user.role in {"STUDENT", "MENTOR", "HOD"}:
        q = student_scope(q, user, db)
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")
    rows = db.execute(q).all()
    return [
        {
            "id": f.id,
            "student_id": f.student_id,
            "roll_no": s.roll_no,
            "student_name": u.name,
            "department_id": s.department_id,
            "kind": f.kind,
            "severity": f.severity,
            "reason": f.reason,
            "created_at": f.created_at,
            "resolved": f.resolved,
        }
        for f, s, u in rows
    ]


@router.get("/summary")
def risk_summary(db: Session = Depends(get_db), user=Depends(current_user)):
    students = db.scalars(student_scope(select(Student), user, db)).all()
    ids = [s.id for s in students]
    flags = (
        db.scalars(select(RiskFlag).where(RiskFlag.student_id.in_(ids), RiskFlag.resolved.is_(False))).all()
        if ids
        else []
    )
    by_student: dict[int, list[RiskFlag]] = {}
    by_severity = {"HIGH": 0, "MED": 0, "LOW": 0}
    by_kind = {"ATTENDANCE": 0, "MARKS": 0, "CGPA": 0, "BACKLOG": 0}
    for f in flags:
        by_student.setdefault(f.student_id, []).append(f)
        by_severity[f.severity] = by_severity.get(f.severity, 0) + 1
        by_kind[f.kind] = by_kind.get(f.kind, 0) + 1
    at_risk_students = sum(
        1
        for fs in by_student.values()
        if any(x.severity == "HIGH" for x in fs) or sum(x.severity == "MED" for x in fs) >= 2
    )
    return {
        "total_students": len(students),
        "at_risk_students": at_risk_students,
        "active_flags": len(flags),
        "by_severity": by_severity,
        "by_kind": by_kind,
    }


@router.post("/recompute")
def recompute(db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))):
    thresholds = Thresholds.from_config()
    students = db.scalars(select(Student).order_by(Student.id)).all()
    total_flags = 0
    at_risk = 0
    for s in students:
        att, prev_att, recent_att = _attendance(db, s.id)
        current_marks = _marks(db, s.id, s.semester)
        previous_marks = _marks(db, s.id, s.semester - 1)
        result = evaluate_student(
            attendance_pct=att,
            previous_attendance_pct=prev_att,
            current_attendance_pct=recent_att,
            internal_avg_pct=current_marks,
            previous_internal_avg_pct=previous_marks,
            cgpa=float(s.cgpa) if s.cgpa is not None else None,
            previous_cgpa=float(s.prev_cgpa) if s.prev_cgpa is not None else None,
            backlog_count=s.backlog_count,
            thresholds=thresholds,
        )
        if result["at_risk"]:
            at_risk += 1
        existing = {
            f.kind: f
            for f in db.scalars(
                select(RiskFlag).where(RiskFlag.student_id == s.id, RiskFlag.resolved.is_(False))
            ).all()
        }
        desired = {f["kind"]: f for f in result["flags"]}
        for kind, old in existing.items():
            if kind not in desired:
                old.resolved = True
                old.resolved_at = dt.datetime.now(dt.timezone.utc)
        for kind, new in desired.items():
            old = existing.get(kind)
            if old:
                old.severity = new["severity"]
                old.reason = new["reason"]
            else:
                db.add(
                    RiskFlag(
                        student_id=s.id,
                        kind=kind,
                        severity=new["severity"],
                        reason=new["reason"],
                    )
                )
            total_flags += 1
    audit(db, user, "RISK_RECOMPUTE", "RISK_FLAGS", total_flags)
    db.commit()
    return {
        "students_scanned": len(students),
        "at_risk_students": at_risk,
        "active_flags": total_flags,
        "message": "Risk flags recomputed using deterministic configured rules",
    }
