"""Student notification centre + a way for staff to send notices."""
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import campus_notices as notices
from app.campus_auth import Caller, caller, demo_auth_enabled, staff

router = APIRouter(prefix="/notifications", tags=["notifications"])


class NoticeIn(BaseModel):
    category: str
    title: str = Field(..., min_length=1, max_length=120)
    body: str = Field("", max_length=600)
    due_at: Optional[str] = None            # ISO date-time, for reminders and deadlines
    student_ref: Optional[str] = Field(None, max_length=64)  # leave empty to reach every student


class ReadIn(BaseModel):
    ids: List[int] = []
    mark_all: bool = False


def _clean_due(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(422, "The date and time look wrong. Please pick them again.")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


@router.get("")
def my_notifications(who: Caller = Depends(caller)):
    return {"items": notices.list_for(who.ref), "unread": notices.unread_count(who.ref)}


@router.get("/unread-count")
def unread(who: Caller = Depends(caller)):
    return {"unread": notices.unread_count(who.ref)}


@router.post("/read")
def read(body: ReadIn, who: Caller = Depends(caller)):
    notices.mark_read(who.ref, body.ids, body.mark_all)
    return {"unread": notices.unread_count(who.ref)}


@router.post("", status_code=201)
def send(body: NoticeIn, who: Caller = Depends(staff)):
    if body.category not in notices.STAFF_CATEGORIES:
        raise HTTPException(422, "Choose a notice type from the list.")
    audience = (body.student_ref or "all").strip() or "all"
    return notices.notify(audience, body.category, body.title.strip(), body.body.strip(),
                          _clean_due(body.due_at), created_by=who.ref)


@router.post("/demo", status_code=201)
def add_samples(who: Caller = Depends(caller)):
    """Local demos only: sends YOU a few personal notices (leave, result, mentor meeting)."""
    if not demo_auth_enabled():
        raise HTTPException(404, "Not found.")
    soon = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(timespec="seconds")
    made = [
        notices.notify(who.ref, "meeting", "Mentor meeting tomorrow",
                       "Bring your progress notes and questions about internships.", soon, tone="info"),
        notices.notify(who.ref, "leave", "Leave request approved",
                       "Your mentor approved your leave request.", tone="ok"),
        notices.notify(who.ref, "leave", "Leave request not approved",
                       "Please meet your mentor to discuss the next steps.", tone="bad"),
        notices.notify(who.ref, "result", "Your DBMS unit test result is out",
                       "Open the Dashboard to see your marks.", tone="info"),
    ]
    return {"items": made}
