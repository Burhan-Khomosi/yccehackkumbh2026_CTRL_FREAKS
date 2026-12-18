from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Student, Faculty, User, RiskFlag
from app.security.dependencies import current_user, require_roles, identity_for, audit
from app.services.allocation import allocate_students, AllocationError

router=APIRouter(prefix="/mentors",tags=["mentors"])

@router.post("/allocate")
def allocate(db:Session=Depends(get_db), user=Depends(require_roles("ADMIN"))):
    students=db.scalars(select(Student).order_by(Student.department_id,Student.id)).all()
    faculty=db.scalars(select(Faculty).order_by(Faculty.department_id,Faculty.id)).all()
    loads=dict(db.execute(select(Student.mentor_id,func.count(Student.id)).where(Student.mentor_id.is_not(None)).group_by(Student.mentor_id)).all())
    risk_ids=set(db.scalars(select(RiskFlag.student_id).where(RiskFlag.resolved.is_(False),RiskFlag.severity=="HIGH")).all())
    student_rows=[{"id":s.id,"department_id":s.department_id} for s in students]
    mentor_rows=[{"id":f.id,"department_id":f.department_id,"capacity":f.mentor_capacity,"load":0} for f in faculty]
    try:
        mapping=allocate_students(student_rows,mentor_rows,risk_ids)
    except AllocationError as exc:
        raise HTTPException(409,str(exc))
    for s in students: s.mentor_id=mapping[s.id]
    audit(db,user,"ALLOCATE","MENTOR_ASSIGNMENTS",len(mapping)); db.commit()
    return {"allocated":len(mapping),"unallocated":[],"assignments":[{"student_id":sid,"mentor_id":mid} for sid,mid in sorted(mapping.items())]}

@router.get("/{mentor_id}/mentees")
def mentees(mentor_id:int,db:Session=Depends(get_db),user=Depends(current_user)):
    own, faculty=identity_for(user,db)
    if user.role=="MENTOR":
        if not faculty or faculty.id!=mentor_id: raise HTTPException(403,"Can only view your own mentees")
    elif user.role=="HOD":
        f=db.get(Faculty,mentor_id)
        if not f or f.department_id!=user.department_id: raise HTTPException(403,"Mentor is outside your department")
    elif user.role not in {"ADMIN"}: raise HTTPException(403,"Not permitted")
    rows=db.execute(select(Student,User).join(User,Student.user_id==User.id).where(Student.mentor_id==mentor_id).order_by(Student.roll_no)).all()
    return [{"id":s.id,"roll_no":s.roll_no,"name":u.name,"semester":s.semester,"cgpa":float(s.cgpa) if s.cgpa is not None else None,"backlog_count":s.backlog_count} for s,u in rows]


@router.get("/loads")
def mentor_loads(db:Session=Depends(get_db),user=Depends(current_user)):
    if user.role not in {"ADMIN","HOD"}: raise HTTPException(403,"Not permitted")
    rows=db.execute(select(Faculty,User).join(User,Faculty.user_id==User.id).order_by(Faculty.department_id,Faculty.id)).all()
    result=[]
    for f,u in rows:
        if user.role=="HOD" and f.department_id!=user.department_id: continue
        load=db.scalar(select(func.count(Student.id)).where(Student.mentor_id==f.id)) or 0
        result.append({"mentor_id":f.id,"name":u.name,"department_id":f.department_id,"capacity":f.mentor_capacity,"load":load})
    return result
