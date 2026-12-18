from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    Certification,
    Club,
    ClubMembership,
    GrowthPlan,
    Hackathon,
    Internship,
    PlacementRecord,
    Project,
    Skill,
    Student,
    User,
)
from app.security.dependencies import audit, can_access_student, current_user, identity_for, require_roles

router = APIRouter(prefix="/dev", tags=["development"])


class SkillIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    level: str


class CertIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    issuer: str = Field(min_length=1, max_length=120)
    issued_on: date | None = None


class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = None
    link: str | None = None


class HackathonIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    result: str | None = None


class InternshipIn(BaseModel):
    company: str = Field(min_length=1, max_length=160)
    role: str = Field(min_length=1, max_length=120)
    from_date: date
    to_date: date


class ClubJoinIn(BaseModel):
    club_id: int
    credits: int = Field(default=1, ge=0, le=10)


class GrowthIn(BaseModel):
    semester: int
    goals_json: dict
    status: str = "DRAFT"


class PlacementIn(BaseModel):
    student_id: int
    company: str = Field(min_length=1, max_length=160)
    status: str
    package: float | None = Field(default=None, ge=0)


def _student_id(db: Session, user: User, requested: int | None = None) -> int:
    if user.role == "STUDENT":
        s, _ = identity_for(user, db)
        if not s:
            raise HTTPException(403, "Student identity missing")
        if requested is not None and requested != s.id:
            raise HTTPException(403, "Cannot edit another student's portfolio")
        return s.id
    if user.role == "ADMIN" and requested is not None:
        return requested
    raise HTTPException(403, "Only a student can edit their own development record")


def _read_scope(db: Session, user: User) -> set[int]:
    q = select(Student.id)
    if user.role == "ADMIN":
        return set(db.scalars(q).all())
    if user.role == "HOD":
        return set(db.scalars(q.where(Student.department_id == user.department_id)).all())
    if user.role == "MENTOR":
        _, f = identity_for(user, db)
        return set(db.scalars(q.where(Student.mentor_id == f.id)).all()) if f else set()
    s, _ = identity_for(user, db)
    return {s.id} if s else set()


def _list(db: Session, user: User, model):
    ids = _read_scope(db, user)
    if not ids:
        return []
    return db.scalars(select(model).where(model.student_id.in_(ids)).order_by(model.id.desc())).all()


def _add(db: Session, user: User, model, values: dict):
    sid = _student_id(db, user)
    obj = model(student_id=sid, **values)
    db.add(obj)
    db.flush()
    audit(db, user, "CREATE", model.__tablename__.upper(), obj.id)
    db.commit()
    return obj


@router.get("/skills")
def skills(db: Session = Depends(get_db), user=Depends(current_user)):
    return [{"id": x.id, "student_id": x.student_id, "name": x.name, "level": x.level} for x in _list(db, user, Skill)]


@router.post("/skills")
def add_skill(b: SkillIn, db: Session = Depends(get_db), user=Depends(current_user)):
    level = b.level.upper()
    if level not in {"BEGINNER", "INTERMEDIATE", "ADVANCED"}:
        raise HTTPException(422, "Invalid skill level")
    sid = _student_id(db, user)
    existing = db.scalar(select(Skill).where(Skill.student_id == sid, Skill.name == b.name.strip()))
    if existing:
        existing.level = level
        audit(db, user, "UPDATE", "SKILLS", existing.id)
        db.commit()
        return {"id": existing.id, "name": existing.name, "level": existing.level}
    x = _add(db, user, Skill, {"name": b.name.strip(), "level": level})
    return {"id": x.id, "name": x.name, "level": x.level}


@router.get("/certifications")
def certifications(db: Session = Depends(get_db), user=Depends(current_user)):
    return [
        {"id": x.id, "student_id": x.student_id, "title": x.title, "issuer": x.issuer, "issued_on": x.issued_on}
        for x in _list(db, user, Certification)
    ]


@router.post("/certifications")
def add_cert(b: CertIn, db: Session = Depends(get_db), user=Depends(current_user)):
    x = _add(db, user, Certification, b.model_dump())
    return {"id": x.id, "title": x.title, "issuer": x.issuer, "issued_on": x.issued_on}


@router.get("/projects")
def projects(db: Session = Depends(get_db), user=Depends(current_user)):
    return [
        {
            "id": x.id,
            "student_id": x.student_id,
            "title": x.title,
            "description": x.description,
            "link": x.link,
        }
        for x in _list(db, user, Project)
    ]


@router.post("/projects")
def add_project(b: ProjectIn, db: Session = Depends(get_db), user=Depends(current_user)):
    x = _add(db, user, Project, b.model_dump())
    return {"id": x.id, "title": x.title, "description": x.description, "link": x.link}


@router.get("/hackathons")
def hackathons(db: Session = Depends(get_db), user=Depends(current_user)):
    return [{"id": x.id, "student_id": x.student_id, "name": x.name, "result": x.result} for x in _list(db, user, Hackathon)]


@router.post("/hackathons")
def add_hackathon(b: HackathonIn, db: Session = Depends(get_db), user=Depends(current_user)):
    x = _add(db, user, Hackathon, b.model_dump())
    return {"id": x.id, "name": x.name, "result": x.result}


@router.get("/internships")
def internships(db: Session = Depends(get_db), user=Depends(current_user)):
    return [
        {
            "id": x.id,
            "student_id": x.student_id,
            "company": x.company,
            "role": x.role,
            "from_date": x.from_date,
            "to_date": x.to_date,
        }
        for x in _list(db, user, Internship)
    ]


@router.post("/internships")
def add_internship(b: InternshipIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if b.to_date < b.from_date:
        raise HTTPException(422, "to_date must be on or after from_date")
    x = _add(db, user, Internship, b.model_dump())
    return {"id": x.id, "company": x.company, "role": x.role}


@router.get("/clubs/catalog")
def club_catalog(db: Session = Depends(get_db), user=Depends(current_user)):
    return [{"id": c.id, "name": c.name} for c in db.scalars(select(Club).order_by(Club.id)).all()]


@router.get("/clubs")
def clubs(db: Session = Depends(get_db), user=Depends(current_user)):
    ids = _read_scope(db, user)
    rows = (
        db.execute(
            select(ClubMembership, Club)
            .join(Club, ClubMembership.club_id == Club.id)
            .where(ClubMembership.student_id.in_(ids))
        ).all()
        if ids
        else []
    )
    return [{"id": m.id, "student_id": m.student_id, "club_id": c.id, "club": c.name, "credits": m.credits} for m, c in rows]


@router.post("/clubs")
def join_club(b: ClubJoinIn, db: Session = Depends(get_db), user=Depends(current_user)):
    sid = _student_id(db, user)
    club = db.get(Club, b.club_id)
    if not club:
        raise HTTPException(404, "Club not found")
    existing = db.scalar(
        select(ClubMembership).where(ClubMembership.student_id == sid, ClubMembership.club_id == b.club_id)
    )
    if existing:
        existing.credits = b.credits
        audit(db, user, "UPDATE", "CLUB_MEMBERSHIPS", existing.id)
        db.commit()
        return {"id": existing.id, "club_id": club.id, "club": club.name, "credits": existing.credits}
    m = _add(db, user, ClubMembership, {"club_id": b.club_id, "credits": b.credits})
    return {"id": m.id, "club_id": club.id, "club": club.name, "credits": m.credits}


@router.get("/growth-plans")
def growth_plans(db: Session = Depends(get_db), user=Depends(current_user)):
    return [
        {
            "id": x.id,
            "student_id": x.student_id,
            "semester": x.semester,
            "goals": x.goals_json,
            "status": x.status,
        }
        for x in _list(db, user, GrowthPlan)
    ]


@router.post("/growth-plans")
def add_growth(b: GrowthIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if not 1 <= b.semester <= 8 or b.status not in {"DRAFT", "ACTIVE", "COMPLETED"}:
        raise HTTPException(422, "Invalid semester or status")
    sid = _student_id(db, user)
    existing = db.scalar(
        select(GrowthPlan).where(GrowthPlan.student_id == sid, GrowthPlan.semester == b.semester)
    )
    if existing:
        existing.goals_json = b.goals_json
        existing.status = b.status
        audit(db, user, "UPDATE", "GROWTH_PLANS", existing.id)
        db.commit()
        return {"id": existing.id, "semester": existing.semester, "status": existing.status, "goals": existing.goals_json}
    x = _add(db, user, GrowthPlan, {"semester": b.semester, "goals_json": b.goals_json, "status": b.status})
    return {"id": x.id, "semester": x.semester, "status": x.status, "goals": x.goals_json}


@router.get("/placements")
def list_placements(db: Session = Depends(get_db), user=Depends(current_user)):
    # RBAC matrix: Student=own, Mentor=no (403), HOD=dept view, Admin/T&P=full
    if user.role == "MENTOR":
        raise HTTPException(403, "Mentors cannot access placement / T&P records")
    q = (
        select(PlacementRecord, Student, User)
        .join(Student, PlacementRecord.student_id == Student.id)
        .join(User, Student.user_id == User.id)
        .order_by(PlacementRecord.id.desc())
    )
    if user.role == "STUDENT":
        s, _ = identity_for(user, db)
        if not s:
            raise HTTPException(403, "Student identity missing")
        q = q.where(PlacementRecord.student_id == s.id)
    elif user.role == "HOD":
        q = q.where(Student.department_id == user.department_id)
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")

    rows = db.execute(q).all()
    return [
        {
            "id": p.id,
            "student_id": p.student_id,
            "roll_no": s.roll_no,
            "student_name": u.name,
            "department_id": s.department_id,
            "company": p.company,
            "status": p.status,
            "package": float(p.package) if p.package is not None else None,
        }
        for p, s, u in rows
    ]


@router.post("/placements")
def create_placement(b: PlacementIn, db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))):
    s = db.get(Student, b.student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    status = b.status.upper()
    if status not in {"APPLIED", "SHORTLISTED", "OFFERED", "JOINED", "REJECTED"}:
        raise HTTPException(422, "Invalid placement status")
    rec = PlacementRecord(
        student_id=s.id,
        company=b.company.strip(),
        status=status,
        package=Decimal(str(b.package)) if b.package is not None else None,
    )
    db.add(rec)
    db.flush()
    audit(db, user, "CREATE", "PLACEMENT_RECORD", rec.id)
    db.commit()
    return {
        "id": rec.id,
        "student_id": rec.student_id,
        "company": rec.company,
        "status": rec.status,
        "package": float(rec.package) if rec.package is not None else None,
    }


@router.get("/placement-readiness/{student_id}")
def placement_readiness(student_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    s = db.get(Student, student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    if not can_access_student(s, user, db):
        raise HTTPException(403, "Student outside your scope")
    skills = db.scalars(select(Skill).where(Skill.student_id == student_id)).all()
    certs = db.scalars(select(Certification).where(Certification.student_id == student_id)).all()
    projects = db.scalars(select(Project).where(Project.student_id == student_id)).all()
    internships = db.scalars(select(Internship).where(Internship.student_id == student_id)).all()
    score = min(25, len(skills) * 5) + min(20, len(certs) * 5) + min(30, len(projects) * 10) + min(
        25, len(internships) * 12.5
    )
    return {
        "student_id": student_id,
        "score": round(score, 1),
        "label": "DEVELOPMENT CHECKLIST SCORE",
        "components": {
            "skills": len(skills),
            "certifications": len(certs),
            "projects": len(projects),
            "internships": len(internships),
        },
        "suggestions": [
            x
            for x, n in [
                ("Add demonstrable skills", len(skills)),
                ("Complete relevant certifications", len(certs)),
                ("Build portfolio projects", len(projects)),
                ("Seek internship experience", len(internships)),
            ]
            if n == 0
        ],
    }
