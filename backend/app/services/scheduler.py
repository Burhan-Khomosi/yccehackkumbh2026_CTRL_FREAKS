"""Deterministic backtracking timetable solver and independent pure checker."""
from collections import defaultdict

def find_conflicts(entries, rooms):
    room_caps = {r["id"]: int(r["capacity"]) for r in rooms}
    conflicts = []
    for i, a in enumerate(entries):
        if room_caps.get(a["room_id"], 0) < int(a["group_size"]):
            conflicts.append({"type":"CAPACITY","entry":a.get("id",i),"message":"Room capacity below group size"})
        for j in range(i+1, len(entries)):
            b = entries[j]
            if a["timeslot_id"] != b["timeslot_id"]: continue
            for key, kind in (("room_id","ROOM"),("faculty_id","FACULTY"),("student_group","GROUP")):
                if a[key] == b[key]:
                    conflicts.append({"type":kind,"entries":[a.get("id",i),b.get("id",j)],"timeslot_id":a["timeslot_id"]})
    return conflicts

def solve_schedule(classes, rooms, timeslots, faculty=None, fixed_entries=None):
    """Assign every class to a room/faculty/slot. Classes require id, student_group, group_size.

    fixed_entries reserve resources. Returns assignments or raises ValueError if infeasible.
    """
    faculty = faculty or []
    fixed_entries = list(fixed_entries or [])
    room_by_id = {r["id"]:r for r in rooms}
    occupied = {"room":set(), "faculty":set(), "group":set()}
    for e in fixed_entries:
        occupied["room"].add((e["room_id"],e["timeslot_id"]))
        occupied["faculty"].add((e["faculty_id"],e["timeslot_id"]))
        occupied["group"].add((e["student_group"],e["timeslot_id"]))
    ordered = sorted(classes, key=lambda c:(-int(c["group_size"]), str(c["student_group"]), c["id"]))
    result = []
    candidates = {}
    for c in ordered:
        eligible_rooms = [r for r in rooms if int(r["capacity"]) >= int(c["group_size"])]
        eligible_faculty = [f for f in faculty if f.get("department_id", c.get("department_id")) == c.get("department_id")]
        if c.get("faculty_id"):
            eligible_faculty = [f for f in eligible_faculty if f["id"] == c["faculty_id"]]
        candidates[c["id"]] = [(r["id"], f["id"], t["id"]) for t in timeslots for f in sorted(eligible_faculty,key=lambda x:x["id"]) for r in sorted(eligible_rooms,key=lambda x:x["id"])]
    def backtrack(i):
        if i == len(ordered): return True
        c = ordered[i]
        for rid,fid,tid in candidates[c["id"]]:
            keys = ((rid,tid),(fid,tid),(c["student_group"],tid))
            if any(k in occupied[name] for k,name in zip(keys,("room","faculty","group"))): continue
            occupied["room"].add(keys[0]); occupied["faculty"].add(keys[1]); occupied["group"].add(keys[2])
            result.append({"class_id":c["id"],"course_id":c.get("course_id",c["id"]),"faculty_id":fid,
                           "room_id":rid,"timeslot_id":tid,"student_group":c["student_group"],"group_size":c["group_size"]})
            if backtrack(i+1): return True
            result.pop()
            occupied["room"].remove(keys[0]); occupied["faculty"].remove(keys[1]); occupied["group"].remove(keys[2])
        return False
    if not backtrack(0):
        raise ValueError("No conflict-free timetable exists for the supplied classes, rooms, faculty and timeslots")
    return result
