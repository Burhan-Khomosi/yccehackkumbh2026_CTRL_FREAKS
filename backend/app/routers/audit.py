from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import AuditLog
from app.security.dependencies import current_user

router=APIRouter(tags=["audit"])
@router.get("/audit")
def audit_log(db:Session=Depends(get_db),user=Depends(current_user)):
    if user.role=="ADMIN":
        rows=db.scalars(select(AuditLog).order_by(AuditLog.at.desc()).limit(500)).all()
    elif user.role=="HOD":
        from app.models import User as U
        rows=db.scalars(select(AuditLog).join(U,AuditLog.user_id==U.id).where(U.department_id==user.department_id).order_by(AuditLog.at.desc()).limit(200)).all()
    else: raise HTTPException(403,"Audit log access denied")
    return [{"id":x.id,"user_id":x.user_id,"role":x.role,"action":x.action,"entity":x.entity,"entity_id":x.entity_id,"at":x.at} for x in rows]
