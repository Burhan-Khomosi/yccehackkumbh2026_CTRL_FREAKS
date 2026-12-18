from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Department, User
from app.security.passwords import verify_password
from app.security.tokens import create_access_token
from app.security.dependencies import current_user, identity_for, audit

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


def _user_payload(user: User, db: Session) -> dict:
    student, faculty = identity_for(user, db)
    dept = db.get(Department, user.department_id) if user.department_id else None
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "department_id": user.department_id,
        "department_name": dept.name if dept else None,
        "student_id": student.id if student else None,
        "faculty_id": faculty.id if faculty else None,
    }


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    token = create_access_token(user.id, user.role)
    audit(db, user, "LOGIN", "USER", user.id)
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _user_payload(user, db),
    }


@router.get("/me")
def me(db: Session = Depends(get_db), user=Depends(current_user)):
    return _user_payload(user, db)
