import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Grievance, Request, Student, User
from app.security.dependencies import audit, current_user, identity_for, student_scope

router = APIRouter(tags=["workflows"])


class RequestIn(BaseModel):
    type: str
    details: str | None = None


class DecisionIn(BaseModel):
    status: str


class GrievanceIn(BaseModel):
    category: str
    text: str = Field(min_length=5)


class GrievancePatch(BaseModel):
    status: str


@router.post("/requests")
def create_request(body: RequestIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role != "STUDENT":
        raise HTTPException(403, "Only students can submit requests")
    s = db.scalar(select(Student).where(Student.user_id == user.id))
    if not s:
        raise HTTPException(403, "Student identity missing")
    kind = body.type.upper()
    if kind not in {"LEAVE", "MEDICAL", "BONAFIDE", "NOC"}:
        raise HTTPException(422, "Invalid request type")
    approver = "MENTOR" if kind in {"LEAVE", "MEDICAL"} else "HOD" if kind == "BONAFIDE" else "ADMIN"
    r = Request(student_id=s.id, type=kind, details=body.details, current_approver_role=approver)
    db.add(r)
    db.flush()
    audit(db, user, "CREATE", "REQUEST", r.id)
    db.commit()
    return {
        "id": r.id,
        "student_id": r.student_id,
        "type": r.type,
        "details": r.details,
        "status": r.status,
        "current_approver_role": r.current_approver_role,
    }


@router.patch("/requests/{request_id}/decision")
def decide_request(request_id: int, body: DecisionIn, db: Session = Depends(get_db), user=Depends(current_user)):
    r = db.get(Request, request_id)
    if not r:
        raise HTTPException(404, "Request not found")
    s = db.get(Student, r.student_id)
    if user.role == "STUDENT":
        raise HTTPException(403, "Students cannot approve requests")
    if user.role == "MENTOR":
        _, fac = identity_for(user, db)
        if not fac or not s or s.mentor_id != fac.id:
            raise HTTPException(403, "Student is not your mentee")
        if r.current_approver_role != "MENTOR":
            raise HTTPException(403, "Request is assigned to another role")
    elif user.role == "HOD":
        if not s or s.department_id != user.department_id:
            raise HTTPException(403, "Student is outside your department")
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")

    status = body.status.upper()
    if status not in {"APPROVED", "REJECTED"}:
        raise HTTPException(422, "status must be APPROVED or REJECTED")
    r.status = status
    r.decided_at = dt.datetime.now(dt.timezone.utc)
    audit(db, user, "DECIDE", "REQUEST", r.id)
    db.commit()
    return {"id": r.id, "status": r.status, "decided_at": r.decided_at}


@router.get("/requests")
def list_requests(db: Session = Depends(get_db), user=Depends(current_user)):
    q = (
        select(Request, Student, User)
        .join(Student, Request.student_id == Student.id)
        .join(User, Student.user_id == User.id)
    )
    q = student_scope(q, user, db)
    rows = db.execute(q.order_by(Request.created_at.desc(), Request.id.desc())).all()
    return [
        {
            "id": r.id,
            "student_id": r.student_id,
            "roll_no": s.roll_no,
            "student_name": u.name,
            "department_id": s.department_id,
            "type": r.type,
            "details": r.details,
            "status": r.status,
            "current_approver_role": r.current_approver_role,
            "created_at": r.created_at,
            "decided_at": r.decided_at,
        }
        for r, s, u in rows
    ]


@router.post("/grievances")
def create_grievance(body: GrievanceIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role != "STUDENT":
        raise HTTPException(403, "Only students can submit grievances")
    s, _ = identity_for(user, db)
    if not s:
        raise HTTPException(403, "Student identity missing")
    g = Grievance(
        student_id=s.id,
        category=body.category.upper(),
        text=body.text,
        sla_due_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3),
        assigned_role="MENTOR",
    )
    db.add(g)
    db.flush()
    audit(db, user, "CREATE", "GRIEVANCE", g.id)
    db.commit()
    return {
        "id": g.id,
        "student_id": g.student_id,
        "category": g.category,
        "status": g.status,
        "sla_due_at": g.sla_due_at,
        "assigned_role": g.assigned_role,
    }


@router.get("/grievances")
def list_grievances(db: Session = Depends(get_db), user=Depends(current_user)):
    q = (
        select(Grievance, Student, User)
        .join(Student, Grievance.student_id == Student.id)
        .join(User, Student.user_id == User.id)
    )
    q = student_scope(q, user, db)
    rows = db.execute(q.order_by(Grievance.created_at.desc(), Grievance.id.desc())).all()
    return [
        {
            "id": g.id,
            "student_id": g.student_id,
            "roll_no": s.roll_no,
            "student_name": u.name,
            "department_id": s.department_id,
            "category": g.category,
            "text": g.text,
            "status": g.status,
            "sla_due_at": g.sla_due_at,
            "assigned_role": g.assigned_role,
            "created_at": g.created_at,
        }
        for g, s, u in rows
    ]


@router.patch("/grievances/{grievance_id}")
def update_grievance(grievance_id: int, body: GrievancePatch, db: Session = Depends(get_db), user=Depends(current_user)):
    g = db.get(Grievance, grievance_id)
    if not g:
        raise HTTPException(404, "Grievance not found")
    s = db.get(Student, g.student_id)
    if user.role == "MENTOR":
        _, f = identity_for(user, db)
        if not f or s.mentor_id != f.id:
            raise HTTPException(403, "Not assigned to you")
    elif user.role == "HOD":
        if s.department_id != user.department_id:
            raise HTTPException(403, "Outside department")
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")
    status = body.status.upper()
    if status not in {"OPEN", "IN_PROGRESS", "RESOLVED", "ESCALATED"}:
        raise HTTPException(422, "Invalid status")
    g.status = status
    if status == "ESCALATED":
        g.assigned_role = "HOD" if user.role == "MENTOR" else "ADMIN"
    audit(db, user, "UPDATE", "GRIEVANCE", g.id)
    db.commit()
    return {"id": g.id, "status": g.status, "assigned_role": g.assigned_role}


@router.get("/grievances/sla")
def grievance_sla(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role not in {"HOD", "ADMIN"}:
        raise HTTPException(403, "HOD or Admin required")
    q = select(Grievance).join(Student, Grievance.student_id == Student.id)
    if user.role == "HOD":
        q = q.where(Student.department_id == user.department_id)
    rows = db.scalars(q.where(Grievance.status != "RESOLVED")).all()
    now = dt.datetime.now(dt.timezone.utc)
    return {
        "open": len(rows),
        "overdue": sum(1 for g in rows if g.sla_due_at < now),
        "items": [
            {
                "id": g.id,
                "student_id": g.student_id,
                "category": g.category,
                "status": g.status,
                "assigned_role": g.assigned_role,
                "sla_due_at": g.sla_due_at,
                "overdue": g.sla_due_at < now,
            }
            for g in rows
        ],
    }
