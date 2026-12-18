from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.db import get_db
from app.models import (
    Attendance,
    Certification,
    ClubMembership,
    Department,
    Faculty,
    Hackathon,
    Internship,
    Project,
    RiskFlag,
    Skill,
    Student,
    User,
)
from app.security.dependencies import can_access_student, current_user, student_scope

router = APIRouter(prefix="/students", tags=["students"])


def _risk_summary(flags: list[RiskFlag]) -> tuple[bool, str]:
    high = any(x.severity == "HIGH" for x in flags)
    med = sum(1 for x in flags if x.severity == "MED")
    at_risk = high or med >= 2
    level = "HIGH" if high else ("MED" if med >= 2 else ("WATCH" if flags else "SAFE"))
    return at_risk, level


@router.get("")
def list_students(db: Session = Depends(get_db), user=Depends(current_user)):
    mentor_user = aliased(User)
    q = (
        select(Student, User, Department, mentor_user)
        .join(User, Student.user_id == User.id)
        .join(Department, Student.department_id == Department.id)
        .outerjoin(Faculty, Student.mentor_id == Faculty.id)
        .outerjoin(mentor_user, Faculty.user_id == mentor_user.id)
        .order_by(Student.roll_no)
    )
    q = student_scope(q, user, db)
    rows = db.execute(q).all()
    ids = [s.id for s, _, _, _ in rows]
    flags: dict[int, list[RiskFlag]] = {}
    if ids:
        for f in db.scalars(
            select(RiskFlag).where(RiskFlag.student_id.in_(ids), RiskFlag.resolved.is_(False))
        ):
            flags.setdefault(f.student_id, []).append(f)

    result = []
    for s, u, d, mu in rows:
        at_risk, risk_level = _risk_summary(flags.get(s.id, []))
        result.append(
            {
                "id": s.id,
                "roll_no": s.roll_no,
                "name": u.name,
                "email": u.email,
                "department_id": s.department_id,
                "department_name": d.name,
                "semester": s.semester,
                "section": s.section,
                "cgpa": float(s.cgpa) if s.cgpa is not None else None,
                "prev_cgpa": float(s.prev_cgpa) if s.prev_cgpa is not None else None,
                "backlog_count": s.backlog_count,
                "mentor_id": s.mentor_id,
                "mentor_name": mu.name if mu else None,
                "at_risk": at_risk,
                "risk_level": risk_level,
            }
        )
    return result


@router.get("/{student_id}")
def get_student(student_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    s = db.get(Student, student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    if not can_access_student(s, user, db):
        raise HTTPException(403, "Student is outside your permitted scope")
    u = db.get(User, s.user_id)
    dept = db.get(Department, s.department_id)
    mentor_name = None
    if s.mentor_id:
        fac = db.get(Faculty, s.mentor_id)
        if fac:
            mu = db.get(User, fac.user_id)
            mentor_name = mu.name if mu else None
    flags = db.scalars(
        select(RiskFlag).where(RiskFlag.student_id == s.id, RiskFlag.resolved.is_(False))
    ).all()
    at_risk, risk_level = _risk_summary(list(flags))
    return {
        "id": s.id,
        "roll_no": s.roll_no,
        "name": u.name,
        "email": u.email,
        "department_id": s.department_id,
        "department_name": dept.name if dept else None,
        "semester": s.semester,
        "section": s.section,
        "cgpa": float(s.cgpa) if s.cgpa is not None else None,
        "prev_cgpa": float(s.prev_cgpa) if s.prev_cgpa is not None else None,
        "backlog_count": s.backlog_count,
        "mentor_id": s.mentor_id,
        "mentor_name": mentor_name,
        "at_risk": at_risk,
        "risk_level": risk_level,
    }


@router.get("/{student_id}/summary")
def student_summary(student_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    s = db.get(Student, student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    if not can_access_student(s, user, db):
        raise HTTPException(403, "Student is outside your permitted scope")
    flags = db.scalars(
        select(RiskFlag).where(RiskFlag.student_id == student_id, RiskFlag.resolved.is_(False))
    ).all()
    skills_count = db.scalar(select(func.count(Skill.id)).where(Skill.student_id == student_id)) or 0
    certs_count = (
        db.scalar(select(func.count(Certification.id)).where(Certification.student_id == student_id)) or 0
    )
    projects_count = db.scalar(select(func.count(Project.id)).where(Project.student_id == student_id)) or 0
    hackathons_count = (
        db.scalar(select(func.count(Hackathon.id)).where(Hackathon.student_id == student_id)) or 0
    )
    internships_count = (
        db.scalar(select(func.count(Internship.id)).where(Internship.student_id == student_id)) or 0
    )
    clubs = db.scalars(select(ClubMembership).where(ClubMembership.student_id == student_id)).all()
    att_rows = db.scalars(select(Attendance.present).where(Attendance.student_id == student_id)).all()
    att_pct = round(100.0 * sum(bool(p) for p in att_rows) / len(att_rows), 1) if att_rows else None
    at_risk, risk_level = _risk_summary(list(flags))
    return {
        "student_id": student_id,
        "at_risk": at_risk,
        "risk_level": risk_level,
        "attendance_pct": att_pct,
        "risk_flags": [{"kind": f.kind, "severity": f.severity, "reason": f.reason} for f in flags],
        "skills_count": skills_count,
        "certifications_count": certs_count,
        "projects_count": projects_count,
        "hackathons_count": hackathons_count,
        "internships_count": internships_count,
        "club_credits": sum(c.credits for c in clubs),
    }
