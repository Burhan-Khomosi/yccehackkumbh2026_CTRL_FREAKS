"""Deterministic repair of entries affected by a room/faculty outage."""
from .scheduler import solve_schedule, find_conflicts

def repair_entries(entries, rooms, faculty, timeslots, *, kind, target_id, affected_slots):
    if kind not in {"ROOM","FACULTY"}: raise ValueError("kind must be ROOM or FACULTY")
    affected_slots = set(affected_slots)
    def is_affected(e):
        return e["timeslot_id"] in affected_slots and e["room_id" if kind=="ROOM" else "faculty_id"] == target_id
    affected = [e for e in entries if is_affected(e)]
    fixed = [e for e in entries if not is_affected(e)]
    if not affected:
        return {"moved":[],"entries":entries,"conflict_count":len(find_conflicts(entries,rooms))}
    usable_rooms = [r for r in rooms if not (kind=="ROOM" and r["id"]==target_id)]
    usable_faculty = [f for f in faculty if not (kind=="FACULTY" and f["id"]==target_id)]
    classes = [{"id":e["id"],"course_id":e["course_id"],"student_group":e["student_group"],
                "group_size":e["group_size"],"department_id":e.get("department_id"),
                **({"faculty_id":e["faculty_id"]} if kind=="ROOM" else {})} for e in affected]
    # Preserve unaffected entries as fixed reservations; affected resources are forbidden.
    assignments = solve_schedule(classes, usable_rooms, timeslots, usable_faculty, fixed)
    by_id = {a["class_id"]:a for a in assignments}
    repaired = []
    moved = []
    for e in entries:
        if e["id"] not in by_id:
            repaired.append(e); continue
        a = by_id[e["id"]]
        new = {**e,"room_id":a["room_id"],"faculty_id":a["faculty_id"],"timeslot_id":a["timeslot_id"]}
        repaired.append(new)
        moved.append({"entry_id":e["id"],"from":{k:e[k] for k in ("room_id","faculty_id","timeslot_id")},
                      "to":{k:new[k] for k in ("room_id","faculty_id","timeslot_id")}})
    conflicts = find_conflicts(repaired,rooms)
    if conflicts: raise ValueError(f"Repair did not satisfy hard constraints: {conflicts}")
    return {"moved":moved,"entries":repaired,"conflict_count":0}
