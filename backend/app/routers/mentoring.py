import datetime as dt

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.db import get_db
from app.models import ActionPlan, Escalation, Faculty, MentorMeeting, Student, User
from app.security.dependencies import audit, can_access_student, current_user, identity_for, student_scope

router = APIRouter(tags=["mentoring"])


class MeetingIn(BaseModel):
    student_id: int
    date: dt.date
    notes: str | None = None
    action_items: list[str] = []


class ActionIn(BaseModel):
    student_id: int
    text: str = Field(min_length=3)
    due_date: dt.date | None = None


class ActionPatch(BaseModel):
    status: str


class EscalationIn(BaseModel):
    student_id: int
    reason: str = Field(min_length=3)


class EscalationPatch(BaseModel):
    status: str | None = None
    escalate_to_admin: bool = False


@router.post("/meetings")
def create_meeting(body: MeetingIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role not in {"MENTOR", "ADMIN"}:
        raise HTTPException(403, "Mentor or Admin required")
    student = db.get(Student, body.student_id)
    if not student:
        raise HTTPException(404, "Student not found")
    _, fac = identity_for(user, db)
    if user.role == "MENTOR" and (not fac or student.mentor_id != fac.id):
        raise HTTPException(403, "Student is not your mentee")
    mentor_id = fac.id if fac else student.mentor_id
    if not mentor_id:
        raise HTTPException(409, "Student has no assigned mentor")
    m = MentorMeeting(
        mentor_id=mentor_id,
        student_id=student.id,
        date=body.date,
        notes=body.notes,
        action_items_json=body.action_items,
    )
    db.add(m)
    db.flush()
    audit(db, user, "CREATE", "MENTOR_MEETING", m.id)
    db.commit()
    return {
        "id": m.id,
        "student_id": m.student_id,
        "mentor_id": m.mentor_id,
        "date": m.date,
        "notes": m.notes,
        "action_items": m.action_items_json,
    }


@router.get("/meetings")
def list_meetings(db: Session = Depends(get_db), user=Depends(current_user)):
    student_user = aliased(User)
    mentor_user = aliased(User)
    q = (
        select(MentorMeeting, Student, student_user, mentor_user)
        .join(Student, MentorMeeting.student_id == Student.id)
        .join(student_user, Student.user_id == student_user.id)
        .join(Faculty, MentorMeeting.mentor_id == Faculty.id)
        .join(mentor_user, Faculty.user_id == mentor_user.id)
    )
    if user.role == "STUDENT":
        own, _ = identity_for(user, db)
        if not own:
            raise HTTPException(403, "Student identity missing")
        q = q.where(MentorMeeting.student_id == own.id)
    elif user.role == "MENTOR":
        _, fac = identity_for(user, db)
        if not fac:
            raise HTTPException(403, "Faculty identity missing")
        q = q.where(MentorMeeting.mentor_id == fac.id)
    elif user.role == "HOD":
        q = q.where(Student.department_id == user.department_id)
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")
    rows = db.execute(q.order_by(MentorMeeting.date.desc(), MentorMeeting.id.desc())).all()
    return [
        {
            "id": m.id,
            "student_id": m.student_id,
            "roll_no": s.roll_no,
            "student_name": su.name,
            "mentor_id": m.mentor_id,
            "mentor_name": mu.name,
            "date": m.date,
            "notes": m.notes,
            "action_items": m.action_items_json,
        }
        for m, s, su, mu in rows
    ]


@router.get("/action-plans")
def list_action_plans(db: Session = Depends(get_db), user=Depends(current_user)):
    student_user = aliased(User)
    q = (
        select(ActionPlan, Student, student_user)
        .join(Student, ActionPlan.student_id == Student.id)
        .join(student_user, Student.user_id == student_user.id)
    )
    q = student_scope(q, user, db)
    rows = db.execute(q.order_by(ActionPlan.created_at.desc(), ActionPlan.id.desc())).all()
    return [
        {
            "id": a.id,
            "student_id": a.student_id,
            "roll_no": s.roll_no,
            "student_name": su.name,
            "mentor_id": a.mentor_id,
            "text": a.text,
            "due_date": a.due_date,
            "status": a.status,
            "created_at": a.created_at,
        }
        for a, s, su in rows
    ]


@router.post("/action-plans")
def create_action_plan(body: ActionIn, db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role not in {"MENTOR", "ADMIN"}:
        raise HTTPException(403, "Mentor or Admin required")
    s = db.get(Student, body.student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    _, fac = identity_for(user, db)
    if user.role == "MENTOR" and (not fac or s.mentor_id != fac.id):
        raise HTTPException(403, "Student is not your mentee")
    mentor_id = fac.id if fac else s.mentor_id
    if not mentor_id:
        raise HTTPException(409, "Student has no mentor")
    a = ActionPlan(student_id=s.id, mentor_id=mentor_id, text=body.text, due_date=body.due_date)
    db.add(a)
    db.flush()
    audit(db, user, "CREATE", "ACTION_PLAN", a.id)
    db.commit()
    return {
        "id": a.id,
        "student_id": a.student_id,
        "mentor_id": a.mentor_id,
        "text": a.text,
        "due_date": a.due_date,
        "status": a.status,
    }


@router.patch("/action-plans/{action_id}")
def update_action_plan(action_id: int, body: ActionPatch, db: Session = Depends(get_db), user=Depends(current_user)):
    a = db.get(ActionPlan, action_id)
    if not a:
        raise HTTPException(404, "Action plan not found")
    if user.role == "MENTOR":
        _, fac = identity_for(user, db)
        if not fac or a.mentor_id != fac.id:
            raise HTTPException(403, "Not your action plan")
    elif user.role == "HOD":
        s = db.get(Student, a.student_id)
        if not s or s.department_id != user.department_id:
            raise HTTPException(403, "Outside your department")
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")
    if body.status not in {"OPEN", "IN_PROGRESS", "DONE", "CANCELLED"}:
        raise HTTPException(422, "Invalid status")
    a.status = body.status
    audit(db, user, "UPDATE", "ACTION_PLAN", a.id)
    db.commit()
    return {"id": a.id, "status": a.status}


@router.get("/escalations")
def list_escalations(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role == "STUDENT":
        raise HTTPException(403, "Students cannot access escalations")
    student_user = aliased(User)
    q = (
        select(Escalation, Student, student_user)
        .join(Student, Escalation.student_id == Student.id)
        .join(student_user, Student.user_id == student_user.id)
    )
    q = student_scope(q, user, db)
    rows = db.execute(q.order_by(Escalation.created_at.desc(), Escalation.id.desc())).all()
    return [
        {
            "id": e.id,
            "student_id": e.student_id,
            "roll_no": s.roll_no,
            "student_name": su.name,
            "department_id": s.department_id,
            "from_role": e.from_role,
            "to_role": e.to_role,
            "reason": e.reason,
            "status": e.status,
            "created_at": e.created_at,
        }
        for e, s, su in rows
    ]


@router.post("/escalations")
def create_escalation(body: EscalationIn, db: Session = Depends(get_db), user=Depends(current_user)):
    s = db.get(Student, body.student_id)
    if not s:
        raise HTTPException(404, "Student not found")
    if not can_access_student(s, user, db):
        raise HTTPException(403, "Student outside your scope")
    chain = {"MENTOR": "HOD", "HOD": "ADMIN"}
    if user.role not in chain:
        raise HTTPException(403, "Only Mentor or HOD can escalate")
    e = Escalation(
        student_id=s.id, from_role=user.role, to_role=chain[user.role], reason=body.reason
    )
    db.add(e)
    db.flush()
    audit(db, user, "CREATE", "ESCALATION", e.id)
    db.commit()
    return {
        "id": e.id,
        "student_id": e.student_id,
        "from_role": e.from_role,
        "to_role": e.to_role,
        "reason": e.reason,
        "status": e.status,
    }


@router.patch("/escalations/{escalation_id}")
def update_escalation(
    escalation_id: int, body: EscalationPatch, db: Session = Depends(get_db), user=Depends(current_user)
):
    e = db.get(Escalation, escalation_id)
    if not e:
        raise HTTPException(404, "Escalation not found")
    s = db.get(Student, e.student_id)
    if user.role == "HOD":
        if not s or s.department_id != user.department_id:
            raise HTTPException(403, "Escalation is outside your department")
    elif user.role != "ADMIN":
        raise HTTPException(403, "Only HOD or Admin can update escalations")

    if body.escalate_to_admin:
        if user.role != "HOD":
            raise HTTPException(403, "Only HOD can escalate further to Admin")
        e.from_role = "HOD"
        e.to_role = "ADMIN"
        e.status = "OPEN"
    elif body.status is not None:
        if body.status not in {"OPEN", "ACKNOWLEDGED", "RESOLVED"}:
            raise HTTPException(422, "status must be OPEN, ACKNOWLEDGED, or RESOLVED")
        e.status = body.status
    else:
        raise HTTPException(422, "Provide status or escalate_to_admin")

    audit(db, user, "UPDATE", "ESCALATION", e.id)
    db.commit()
    return {
        "id": e.id,
        "student_id": e.student_id,
        "from_role": e.from_role,
        "to_role": e.to_role,
        "status": e.status,
    }
