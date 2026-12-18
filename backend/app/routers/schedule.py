from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    Course,
    Department,
    Disruption,
    DisruptionSlot,
    Faculty,
    Room,
    Student,
    Timeslot,
    TimetableEntry,
    User,
)
from app.security.dependencies import audit, current_user, require_roles
from app.services.repair import repair_entries
from app.services.scheduler import find_conflicts, solve_schedule

router = APIRouter(prefix="/schedule", tags=["schedule"])

_KNOWN_DEPT_CODES = {
    "Computer Science and Engineering": "CSE",
    "Information Technology": "IT",
    "Electronics and Communication Engineering": "ECE",
    "Mechanical Engineering": "MECH",
}


def _dept_code(name: str) -> str:
    if name in _KNOWN_DEPT_CODES:
        return _KNOWN_DEPT_CODES[name]
    initials = "".join(word[0] for word in name.split() if word and word[0].isupper())
    return (initials or name[:6]).upper()[:8]


def _group_label(dept_name: str, semester: int, section: str) -> str:
    return f"{_dept_code(dept_name)}-S{semester}-{section}"


class DisruptionIn(BaseModel):
    kind: str
    room_id: int | None = None
    faculty_id: int | None = None
    timeslot_ids: list[int] = Field(min_length=1)
    note: str | None = None


def _rooms(db: Session) -> list[dict]:
    return [
        {"id": r.id, "capacity": r.capacity, "name": r.name, "type": r.type}
        for r in db.scalars(select(Room).order_by(Room.id)).all()
    ]


def _faculty(db: Session) -> list[dict]:
    rows = db.execute(select(Faculty, User).join(User, Faculty.user_id == User.id).order_by(Faculty.id)).all()
    return [
        {"id": f.id, "department_id": f.department_id, "name": u.name}
        for f, u in rows
    ]


def _slots(db: Session) -> list[dict]:
    return [
        {"id": t.id, "day": t.day, "period": t.period}
        for t in db.scalars(select(Timeslot).order_by(Timeslot.id)).all()
    ]


def _group_sizes(db: Session) -> dict[str, int]:
    size_rows = db.execute(
        select(Student.department_id, Student.semester, Student.section, func.count(Student.id)).group_by(
            Student.department_id, Student.semester, Student.section
        )
    ).all()
    dept_names = {d.id: d.name for d in db.scalars(select(Department)).all()}
    return {_group_label(dept_names[d], sem, sec): n for d, sem, sec, n in size_rows}


@router.get("")
def get_schedule(db: Session = Depends(get_db), user=Depends(current_user)):
    q = (
        select(TimetableEntry, Course, Faculty, User, Room, Timeslot)
        .join(Course, TimetableEntry.course_id == Course.id)
        .join(Faculty, TimetableEntry.faculty_id == Faculty.id)
        .join(User, Faculty.user_id == User.id)
        .join(Room, TimetableEntry.room_id == Room.id)
        .join(Timeslot, TimetableEntry.timeslot_id == Timeslot.id)
        .order_by(Timeslot.id, TimetableEntry.id)
    )
    if user.role == "STUDENT":
        own = db.scalar(select(Student).where(Student.user_id == user.id))
        if not own:
            raise HTTPException(403, "Student identity missing")
        dept = db.get(Department, own.department_id)
        group = _group_label(dept.name, own.semester, own.section)
        q = q.where(TimetableEntry.student_group == group)
    elif user.role == "MENTOR":
        fac = db.scalar(select(Faculty).where(Faculty.user_id == user.id))
        if not fac:
            raise HTTPException(403, "Faculty identity missing")
        q = q.where(TimetableEntry.faculty_id == fac.id)
    elif user.role == "HOD":
        q = q.where(Course.department_id == user.department_id)
    elif user.role != "ADMIN":
        raise HTTPException(403, "Not permitted")

    rows = db.execute(q).all()
    size_map = _group_sizes(db)
    return [
        {
            "id": e.id,
            "course_id": c.id,
            "course_code": c.code,
            "course": c.name,
            "department_id": c.department_id,
            "faculty_id": f.id,
            "faculty": u.name,
            "room_id": r.id,
            "room": r.name,
            "room_capacity": r.capacity,
            "timeslot_id": t.id,
            "day": t.day,
            "period": t.period,
            "student_group": e.student_group,
            "group_size": size_map.get(e.student_group, 1),
        }
        for e, c, f, u, r, t in rows
    ]


@router.get("/meta")
def schedule_meta(db: Session = Depends(get_db), user=Depends(current_user)):
    return {
        "rooms": _rooms(db),
        "timeslots": _slots(db),
        "faculty": _faculty(db) if user.role in {"ADMIN", "HOD"} else [],
    }


@router.get("/disruptions")
def list_disruptions(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role not in {"ADMIN", "HOD"}:
        raise HTTPException(403, "Not permitted")
    disruptions = db.scalars(select(Disruption).order_by(Disruption.created_at.desc()).limit(50)).all()
    room_names = {r.id: r.name for r in db.scalars(select(Room)).all()}
    fac_rows = db.execute(select(Faculty.id, User.name).join(User, Faculty.user_id == User.id)).all()
    fac_names = {fid: uname for fid, uname in fac_rows}
    slot_map = {t.id: f"{t.day} P{t.period}" for t in db.scalars(select(Timeslot)).all()}
    ds_rows = db.scalars(select(DisruptionSlot)).all()
    slots_by_d: dict[int, list[int]] = {}
    for ds in ds_rows:
        slots_by_d.setdefault(ds.disruption_id, []).append(ds.timeslot_id)

    return [
        {
            "id": d.id,
            "kind": d.kind,
            "room_id": d.room_id,
            "faculty_id": d.faculty_id,
            "target_name": room_names.get(d.room_id) if d.kind == "ROOM" else fac_names.get(d.faculty_id),
            "timeslot_ids": slots_by_d.get(d.id, []),
            "timeslot_labels": [slot_map.get(sid, str(sid)) for sid in slots_by_d.get(d.id, [])],
            "note": d.note,
            "resolved": d.resolved,
            "created_at": d.created_at,
        }
        for d in disruptions
    ]


@router.get("/conflicts")
def conflicts(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role not in {"ADMIN", "HOD"}:
        raise HTTPException(403, "Not permitted")
    rows = db.execute(select(TimetableEntry, Course).join(Course, TimetableEntry.course_id == Course.id)).all()
    sizes = _group_sizes(db)
    entries = [
        {
            "id": e.id,
            "room_id": e.room_id,
            "faculty_id": e.faculty_id,
            "timeslot_id": e.timeslot_id,
            "student_group": e.student_group,
            "group_size": sizes.get(e.student_group, 1),
        }
        for e, c in rows
    ]
    found = find_conflicts(entries, _rooms(db))
    return {"conflict_count": len(found), "conflicts": found}


@router.post("/generate")
def generate(db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))):
    courses = db.scalars(select(Course).order_by(Course.department_id, Course.semester, Course.id)).all()
    students = db.execute(
        select(Student.department_id, Student.semester, Student.section, func.count(Student.id)).group_by(
            Student.department_id, Student.semester, Student.section
        )
    ).all()
    dept = {d.id: d.name for d in db.scalars(select(Department)).all()}
    sizes = {(d, s, sec): n for d, s, sec, n in students}
    classes = []
    for c in courses:
        for (did, sem, sec), size in sorted(sizes.items()):
            if did == c.department_id and sem == c.semester:
                classes.append(
                    {
                        "id": f"{c.id}:{sec}",
                        "course_id": c.id,
                        "faculty_id": c.faculty_id,
                        "department_id": c.department_id,
                        "student_group": _group_label(dept[did], sem, sec),
                        "group_size": size,
                    }
                )
    try:
        assignments = solve_schedule(classes, _rooms(db), _slots(db), _faculty(db))
        db.query(TimetableEntry).delete(synchronize_session=False)
        for a in assignments:
            db.add(
                TimetableEntry(
                    course_id=a["course_id"],
                    faculty_id=a["faculty_id"],
                    room_id=a["room_id"],
                    timeslot_id=a["timeslot_id"],
                    student_group=a["student_group"],
                )
            )
        db.flush()
        audit(db, user, "SCHEDULE_GENERATE", "TIMETABLE", len(assignments))
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(409, f"Timetable generation failed safely: {str(exc)}")
    return {"scheduled": len(assignments), "conflict_count": 0}


@router.post("/disruptions")
def disrupt(body: DisruptionIn, db: Session = Depends(get_db), user=Depends(require_roles("ADMIN"))):
    kind = body.kind.upper()
    if kind not in {"ROOM", "FACULTY"}:
        raise HTTPException(422, "kind must be ROOM or FACULTY")
    if kind == "ROOM" and (body.room_id is None or body.faculty_id is not None):
        raise HTTPException(422, "ROOM disruption requires room_id only")
    if kind == "FACULTY" and (body.faculty_id is None or body.room_id is not None):
        raise HTTPException(422, "FACULTY disruption requires faculty_id only")
    if kind == "ROOM" and not db.get(Room, body.room_id):
        raise HTTPException(404, "Room not found")
    if kind == "FACULTY" and not db.get(Faculty, body.faculty_id):
        raise HTTPException(404, "Faculty not found")
    valid_slots = set(db.scalars(select(Timeslot.id).where(Timeslot.id.in_(body.timeslot_ids))).all())
    if valid_slots != set(body.timeslot_ids):
        raise HTTPException(422, "One or more timeslot IDs are invalid")

    rows = db.scalars(select(TimetableEntry).order_by(TimetableEntry.id)).all()
    size_map = _group_sizes(db)
    course_map = {c.id: c for c in db.scalars(select(Course)).all()}
    room_map = {r.id: r.name for r in db.scalars(select(Room)).all()}
    slot_map = {t.id: f"{t.day} P{t.period}" for t in db.scalars(select(Timeslot)).all()}
    fac_map = {f["id"]: f["name"] for f in _faculty(db)}

    entries = []
    for e in rows:
        c = course_map[e.course_id]
        entries.append(
            {
                "id": e.id,
                "course_id": e.course_id,
                "department_id": c.department_id,
                "room_id": e.room_id,
                "faculty_id": e.faculty_id,
                "timeslot_id": e.timeslot_id,
                "student_group": e.student_group,
                "group_size": size_map.get(e.student_group, 1),
            }
        )
    try:
        result = repair_entries(
            entries,
            _rooms(db),
            _faculty(db),
            _slots(db),
            kind=kind,
            target_id=body.room_id if kind == "ROOM" else body.faculty_id,
            affected_slots=body.timeslot_ids,
        )
        d = Disruption(
            kind=kind,
            room_id=body.room_id,
            faculty_id=body.faculty_id,
            created_by=user.id,
            note=body.note,
            resolved=True,
        )
        db.add(d)
        db.flush()
        for sid in body.timeslot_ids:
            db.add(DisruptionSlot(disruption_id=d.id, timeslot_id=sid))
        byid = {e["id"]: e for e in result["entries"]}
        entry_meta = {e.id: e for e in rows}
        for e in rows:
            new = byid[e.id]
            e.room_id = new["room_id"]
            e.faculty_id = new["faculty_id"]
            e.timeslot_id = new["timeslot_id"]
        audit(db, user, "SCHEDULE_REPAIR", "DISRUPTION", d.id)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(409, f"Disruption could not be repaired; timetable unchanged: {str(exc)}")

    enriched_moved = []
    for m in result["moved"]:
        orig = entry_meta[m["entry_id"]]
        c = course_map[orig.course_id]
        enriched_moved.append(
            {
                "entry_id": m["entry_id"],
                "course": c.name,
                "student_group": orig.student_group,
                "from": {
                    **m["from"],
                    "room": room_map.get(m["from"]["room_id"]),
                    "faculty": fac_map.get(m["from"]["faculty_id"]),
                    "timeslot": slot_map.get(m["from"]["timeslot_id"]),
                },
                "to": {
                    **m["to"],
                    "room": room_map.get(m["to"]["room_id"]),
                    "faculty": fac_map.get(m["to"]["faculty_id"]),
                    "timeslot": slot_map.get(m["to"]["timeslot_id"]),
                },
            }
        )
    return {
        "disruption_id": d.id,
        "moved": enriched_moved,
        "unresolved": [],
        "conflict_count": 0,
    }
