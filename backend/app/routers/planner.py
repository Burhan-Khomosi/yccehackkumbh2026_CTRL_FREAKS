from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.planner import AcademicPlannerItem
from app.security.dependencies import current_user
router = APIRouter(prefix="/planner", tags=["planner"])

PlannerKind = Literal["ASSIGNMENT", "EXAM", "EXTRA_CLASS", "REMINDER"]
PlannerPriority = Literal["LOW", "MEDIUM", "HIGH"]


class PlannerItemCreate(BaseModel):
    kind: PlannerKind
    title: str = Field(..., min_length=1, max_length=180)
    notes: str | None = None
    due_at: datetime
    course_code: str | None = Field(default=None, max_length=32)
    student_group: str | None = Field(default=None, max_length=64)
    room_name: str | None = Field(default=None, max_length=64)
    timeslot_label: str | None = Field(default=None, max_length=64)
    priority: PlannerPriority = "MEDIUM"
    remind_before_hours: int = Field(default=24, ge=0, le=336)


class PlannerItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=180)
    notes: str | None = None
    due_at: datetime | None = None
    room_name: str | None = None
    timeslot_label: str | None = None
    priority: PlannerPriority | None = None
    completed: bool | None = None
    remind_before_hours: int | None = Field(default=None, ge=0, le=336)


class PlannerItemOut(BaseModel):
    id: int
    owner_user_id: int
    department_id: int | None
    student_group: str | None
    course_code: str | None
    kind: str
    title: str
    notes: str | None
    due_at: datetime
    room_name: str | None
    timeslot_label: str | None
    priority: str
    completed: bool
    remind_before_hours: int
    conflict_warning: str | None

    class Config:
        from_attributes = True


def _detect_extra_class_conflict(
    db: Session,
    owner_user_id: int,
    payload: PlannerItemCreate,
) -> str | None:
    if payload.kind != "EXTRA_CLASS" or not payload.timeslot_label:
        return None
    existing = (
        db.execute(
            select(AcademicPlannerItem).where(
                AcademicPlannerItem.owner_user_id == owner_user_id,
                AcademicPlannerItem.kind == "EXTRA_CLASS",
                AcademicPlannerItem.timeslot_label == payload.timeslot_label,
                AcademicPlannerItem.completed.is_(False),
            )
        )
        .scalars()
        .all()
    )
    for item in existing:
        if payload.room_name and item.room_name and payload.room_name.lower() == item.room_name.lower():
            return f"Room clash with '{item.title}' at {payload.timeslot_label}"
        if payload.student_group and item.student_group and payload.student_group == item.student_group:
            return f"Group clash with '{item.title}' at {payload.timeslot_label}"
    return None


@router.get("/items", response_model=list[PlannerItemOut])
def list_items(
    kind: PlannerKind | None = Query(default=None),
    include_completed: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user=Depends(current_user),
):
    stmt = select(AcademicPlannerItem).where(AcademicPlannerItem.owner_user_id == current_user.id)
    if kind:
        stmt = stmt.where(AcademicPlannerItem.kind == kind)
    if not include_completed:
        stmt = stmt.where(AcademicPlannerItem.completed.is_(False))
    stmt = stmt.order_by(AcademicPlannerItem.due_at.asc())
    return db.execute(stmt).scalars().all()


@router.post("/items", response_model=PlannerItemOut, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: PlannerItemCreate,
    db: Session = Depends(get_db),
    current_user=Depends(current_user),
):
    conflict = _detect_extra_class_conflict(db, current_user.id, payload)
    item = AcademicPlannerItem(
        owner_user_id=current_user.id,
        department_id=getattr(current_user, "department_id", None),
        student_group=payload.student_group,
        course_code=payload.course_code,
        kind=payload.kind,
        title=payload.title,
        notes=payload.notes,
        due_at=payload.due_at,
        room_name=payload.room_name,
        timeslot_label=payload.timeslot_label,
        priority=payload.priority,
        remind_before_hours=payload.remind_before_hours,
        conflict_warning=conflict,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.patch("/items/{item_id}", response_model=PlannerItemOut)
def update_item(
    item_id: int,
    payload: PlannerItemUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(current_user),
):
    item = db.get(AcademicPlannerItem, item_id)
    if not item or item.owner_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Planner item not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(current_user),
):
    item = db.get(AcademicPlannerItem, item_id)
    if not item or item.owner_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Planner item not found")
    db.delete(item)
    db.commit()


@router.get("/reminders/due", response_model=list[PlannerItemOut])
def due_reminders(
    window_hours: int = Query(default=48, ge=1, le=720),
    db: Session = Depends(get_db),
    current_user=Depends(current_user),
):
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(hours=window_hours)
    stmt = (
        select(AcademicPlannerItem)
        .where(
            AcademicPlannerItem.owner_user_id == current_user.id,
            AcademicPlannerItem.completed.is_(False),
            AcademicPlannerItem.due_at <= cutoff,
        )
        .order_by(AcademicPlannerItem.due_at.asc())
    )
    return db.execute(stmt).scalars().all()