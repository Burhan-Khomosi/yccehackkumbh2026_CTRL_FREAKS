from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.db import get_db
from app.models import User, Student, Faculty
from app.security.tokens import decode_access_token

bearer = HTTPBearer(auto_error=False)

def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)):
    if not credentials: raise HTTPException(401, "Authentication required")
    try: payload = decode_access_token(credentials.credentials); uid = int(payload["sub"])
    except Exception: raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, uid)
    if not user or not user.is_active: raise HTTPException(401, "Inactive or unknown user")
    return user

def require_roles(*roles):
    def dependency(user=Depends(current_user)):
        if user.role not in roles: raise HTTPException(403, "Insufficient role")
        return user
    return dependency

def identity_for(user, db):
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    faculty = db.scalar(select(Faculty).where(Faculty.user_id == user.id))
    return student, faculty

def audit(db, user, action, entity, entity_id=None):
    from app.models import AuditLog
    db.add(AuditLog(user_id=user.id if user else None, role=user.role if user else None,
                    action=action, entity=entity, entity_id=entity_id))

def student_scope(query, user, db, student_model=Student):
    student, faculty = identity_for(user, db)
    if user.role == "ADMIN": return query
    if user.role == "HOD": return query.where(student_model.department_id == user.department_id)
    if user.role == "MENTOR":
        if not faculty: raise HTTPException(403, "Faculty identity missing")
        return query.where(student_model.mentor_id == faculty.id)
    if not student: raise HTTPException(403, "Student identity missing")
    return query.where(student_model.id == student.id)

def can_access_student(student, user, db):
    if user.role == "ADMIN": return True
    if user.role == "HOD": return student.department_id == user.department_id
    if user.role == "STUDENT":
        own, _ = identity_for(user, db); return own is not None and own.id == student.id
    if user.role == "MENTOR":
        _, fac = identity_for(user, db); return fac is not None and student.mentor_id == fac.id
    return False
