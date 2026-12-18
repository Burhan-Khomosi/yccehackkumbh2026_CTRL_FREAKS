"""Pure, deterministic builder for the demo dataset. No database, no bcrypt, no clock.

build_dataset() returns plain rows per table plus the ground truth, so it can be tested on its
own. generate_seed.py persists it. Same code => same rows, byte for byte.
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from decimal import Decimal

from seed import pools
from seed.planting import (
    ARCHETYPE_BY_NAME,
    ARCHETYPES,
    ATT_PER_HALF,
    P1_START,
    P2_START,
    PERIOD_SPLIT,
    SEED,
    CourseRef,
    expected_flags,
    is_at_risk,
    realise,
    rng_for,
    rsample,
    sort_key,
)

ACTIVE_SEMESTERS = (1, 3, 5, 7)  # the odd-semester term currently running
ADMIT_YEAR = {1: 2026, 3: 2025, 5: 2024, 7: 2023}
STUDENTS_PER_GROUP = 19
FACULTY_PER_DEPT = 8  # 1 HOD (mentor capacity 0) + 7 mentors
DAYS = ("MON", "TUE", "WED", "THU", "FRI")
PERIODS = 6
UTC = dt.timezone.utc

DEMO_EMAILS = {"student": "student@demo.local", "mentor": "mentor@demo.local",
               "hod": "hod@demo.local", "admin": "admin@demo.local"}
DEMO_STUDENT_ARCHETYPE = "two_med_att_backlog"  # an at-risk student, so the demo dashboards are not empty

# Parents first, so foreign keys are satisfied while inserting.
INSERT_ORDER = [
    "departments", "users", "faculty", "courses", "rooms", "timeslots", "clubs", "students",
    "attendance", "marks", "mentor_meetings", "action_plans", "skills", "certifications", "projects",
    "hackathons", "internships", "placement_records", "club_memberships", "growth_plans",
    "requests", "grievances",
]

_MEETING_NOTES = ["Discussed attendance and study routine.", "Reviewed internal marks and agreed a revision plan.",
                  "Talked about workload and time management.", "Followed up on earlier action items."]
_ACTION_ITEMS = ["Attend all classes for the next 3 weeks", "Meet the subject teacher about doubts",
                 "Revise last unit and solve 2 past papers", "Weekly check-in with mentor",
                 "Join the peer study group"]
_GOALS = ["Raise internal average", "Improve attendance above 85%", "Complete one certification",
          "Build one portfolio project", "Prepare for placements"]
_GRIEVANCE_TEXT = {"ACADEMIC": "Unclear internal marks evaluation.", "FACILITIES": "Projector not working in the classroom.",
                   "ADMINISTRATIVE": "Delay in issuing a document.", "OTHER": "General concern about the schedule."}
_APPROVER = {"LEAVE": "MENTOR", "MEDICAL": "HOD", "BONAFIDE": "ADMIN", "NOC": "ADMIN"}


@dataclass
class Dataset:
    tables: dict[str, list[dict]]
    ground_truth: dict


def _group(code: str, semester: int, section: str = "A") -> str:
    return f"{code}-S{semester}-{section}"


def build_dataset() -> Dataset:
    t: dict[str, list[dict]] = {name: [] for name in INSERT_ORDER}
    dept_id: dict[str, int] = {}
    for i, (code, _prefix, name) in enumerate(pools.DEPARTMENTS, start=1):
        t["departments"].append({"id": i, "name": name})
        dept_id[code] = i

    # ---- users: admin, then faculty (HOD + mentors), students come later ------------------------
    user_seq = 0

    def add_user(email, role, department_id, name) -> int:
        nonlocal user_seq
        user_seq += 1
        t["users"].append({"id": user_seq, "email": email, "role": role,
                           "department_id": department_id, "name": name})
        return user_seq

    add_user(DEMO_EMAILS["admin"], "ADMIN", None, "System Administrator")

    fac_ids: dict[str, list[int]] = {}
    fid = 0
    for code, _p, _n in pools.DEPARTMENTS:
        fac_ids[code] = []
        for j in range(FACULTY_PER_DEPT):
            fid += 1
            rng = rng_for("faculty", code, j)
            first, last = pools.FIRST_NAMES[rng.randint(0, 39)], pools.LAST_NAMES[rng.randint(0, 29)]
            title = "Dr." if j == 0 else "Prof."
            uid = add_user(f"{first}.{last}.{code}{j + 1}@faculty.ycce.local".lower(),
                           "HOD" if j == 0 else "MENTOR", dept_id[code], f"{title} {first} {last}")
            t["faculty"].append({"id": fid, "user_id": uid, "department_id": dept_id[code],
                                 "mentor_capacity": 0 if j == 0 else rng.randint(15, 20)})
            fac_ids[code].append(fid)

    # ---- course catalogue: 8 semesters x 5 courses per department ------------------------------
    course_refs: dict[tuple[str, int], list[CourseRef]] = {}
    cid = 0
    for code, _p, _n in pools.DEPARTMENTS:
        n = 0
        for sem in range(1, 9):
            refs = []
            for pos in range(5):
                cid += 1
                if sem <= 2:
                    title = pools.FIRST_YEAR_TITLES[sem][pos]
                else:
                    k = (sem - 3) * 5 + pos
                    title = f"{pools.DEPT_AREAS[code][k % 10]} {pools.LEVELS[k // 10]}"
                t["courses"].append({"id": cid, "code": f"{code}{sem}{pos + 1:02d}", "department_id": dept_id[code],
                                     "semester": sem, "name": title, "credits": 4 if pos == 0 else 3,
                                     "faculty_id": fac_ids[code][n % FACULTY_PER_DEPT]})
                refs.append(CourseRef(cid, pos))
                n += 1
            course_refs[(code, sem)] = refs

    for i, (name, cap, typ) in enumerate(pools.ROOMS, start=1):
        t["rooms"].append({"id": i, "name": name, "capacity": cap, "type": typ})
    tid = 0
    for day in DAYS:
        for period in range(1, PERIODS + 1):
            tid += 1
            t["timeslots"].append({"id": tid, "day": day, "period": period})
    for i, name in enumerate(pools.CLUBS, start=1):
        t["clubs"].append({"id": i, "name": name})

    # ---- students -------------------------------------------------------------------------------
    students: list[dict] = []
    for code, prefix, _n in pools.DEPARTMENTS:
        for sem in ACTIVE_SEMESTERS:
            for i in range(STUDENTS_PER_GROUP):
                roll = f"{prefix}{ADMIT_YEAR[sem] % 100:02d}{i + 1:03d}"
                rng = rng_for("student", roll)
                name = f"{pools.FIRST_NAMES[rng.randint(0, 39)]} {pools.LAST_NAMES[rng.randint(0, 29)]}"
                uid = add_user(f"{roll.lower()}@students.ycce.local", "STUDENT", dept_id[code], name)
                students.append({"id": len(students) + 1, "user_id": uid, "roll_no": roll,
                                 "department_id": dept_id[code], "dept_code": code, "semester": sem,
                                 "section": "A", "cgpa": None, "prev_cgpa": None, "backlog_count": 0,
                                 "mentor_id": None})

    # ---- plant archetypes (stable pseudo-random order, fixed archetype order) -------------------
    assigned: dict[str, str] = {}
    order = sorted(students, key=lambda s: sort_key("assign", s["roll_no"]))
    for arch in ARCHETYPES:
        picked = 0
        for s in order:
            if s["roll_no"] in assigned or (arch.needs_prev and s["semester"] < 3):
                continue
            assigned[s["roll_no"]] = arch.name
            picked += 1
            if picked == arch.count:
                break
        if picked != arch.count:
            raise ValueError(f"not enough eligible students for archetype {arch.name}")

    # ---- realise attendance, marks, CGPA and backlogs -------------------------------------------
    for s in students:
        arch = ARCHETYPE_BY_NAME[assigned.get(s["roll_no"], "healthy")]
        s["archetype"] = arch.name
        s["flags"] = expected_flags(arch.components)
        prev = course_refs.get((s["dept_code"], s["semester"] - 1)) if s["semester"] >= 3 else None
        r = realise(rng_for("realise", s["roll_no"]), arch.components, s["semester"],
                    course_refs[(s["dept_code"], s["semester"])], prev)
        s["cgpa"], s["prev_cgpa"], s["backlog_count"] = r.cgpa, r.prev_cgpa, r.backlog_count
        t["attendance"] += [{"student_id": s["id"], **a} for a in r.attendance]
        t["marks"] += [{"student_id": s["id"], **m} for m in r.marks]

    # ---- initial mentor assignment (least loaded first, never above capacity) -------------------
    # Milestone 4 replaces this with the allocation engine; this only gives the demo data valid mentors.
    for code, _p, _n in pools.DEPARTMENTS:
        mentors = [f for f in t["faculty"] if f["department_id"] == dept_id[code] and f["mentor_capacity"] > 0]
        load = {f["id"]: 0 for f in mentors}
        for s in sorted((x for x in students if x["dept_code"] == code), key=lambda x: x["roll_no"]):
            open_ = [f for f in mentors if load[f["id"]] < f["mentor_capacity"]]
            if not open_:
                raise ValueError(f"not enough mentor capacity in {code}")
            f = min(open_, key=lambda f: (load[f["id"]], f["id"]))
            s["mentor_id"] = f["id"]
            load[f["id"]] += 1

    # ---- meetings and action plans ---------------------------------------------------------------
    for s in students:
        rng = rng_for("meetings", s["roll_no"])
        risky = is_at_risk(s["flags"])
        if risky:
            n_meet = rng.randint(1, 3)
        elif s["flags"]:
            n_meet = rng.randint(0, 1)
        else:
            n_meet = 1 if rng.randint(1, 100) <= 15 else 0
        for _ in range(n_meet):
            when = dt.date(2026, 8, 10) + dt.timedelta(days=rng.randint(0, 100))
            items = [_ACTION_ITEMS[rng.randint(0, 4)] for _ in range(rng.randint(1, 2))]
            t["mentor_meetings"].append({"mentor_id": s["mentor_id"], "student_id": s["id"], "date": when,
                                         "notes": _MEETING_NOTES[rng.randint(0, 3)],
                                         "action_items_json": sorted(set(items))})
        if risky and rng.randint(1, 100) <= 70:
            t["action_plans"].append({
                "student_id": s["id"], "mentor_id": s["mentor_id"], "text": _ACTION_ITEMS[rng.randint(0, 4)],
                "due_date": dt.date(2026, 12, 15) + dt.timedelta(days=rng.randint(0, 30)),
                "status": ("OPEN", "IN_PROGRESS", "DONE")[rng.randint(0, 2)]})

    # ---- development modules ---------------------------------------------------------------------
    levels = ("BEGINNER", "INTERMEDIATE", "ADVANCED")
    statuses = ("APPLIED", "SHORTLISTED", "OFFERED", "JOINED", "REJECTED")
    for s in students:
        rng, sem, sid = rng_for("dev", s["roll_no"]), s["semester"], s["id"]
        for name in rsample(rng, pools.SKILLS, rng.randint(2, 5)):
            t["skills"].append({"student_id": sid, "name": name, "level": levels[rng.randint(0, 2)]})
        for title, issuer in rsample(rng, pools.CERTIFICATIONS, rng.randint(0, 2 if sem >= 3 else 1)):
            t["certifications"].append({"student_id": sid, "title": title, "issuer": issuer,
                                        "issued_on": dt.date(2025, 6, 1) + dt.timedelta(days=rng.randint(0, 500))})
        if sem >= 3:
            for title in rsample(rng, pools.PROJECT_TITLES, rng.randint(0, 2)):
                t["projects"].append({"student_id": sid, "title": title,
                                      "description": f"{title}: semester project.", "link": None})
            if rng.randint(0, 1):
                t["hackathons"].append({"student_id": sid, "name": pools.HACKATHONS[rng.randint(0, 3)],
                                        "result": pools.HACKATHON_RESULTS[rng.randint(0, 3)]})
        if sem >= 5 and rng.randint(1, 100) <= 40:
            start = dt.date(2026, 5, 18)
            t["internships"].append({"student_id": sid, "company": pools.COMPANIES[rng.randint(0, 7)],
                                     "role": pools.INTERN_ROLES[rng.randint(0, 4)], "from_date": start,
                                     "to_date": start + dt.timedelta(days=rng.randint(45, 60))})
        if sem == 7:
            for company in rsample(rng, pools.COMPANIES, rng.randint(1, 3)):
                status = statuses[rng.randint(0, 4)]
                pkg = Decimal(rng.randint(30, 120)) / 10 if status in ("OFFERED", "JOINED") else None
                t["placement_records"].append({"student_id": sid, "company": company,
                                               "status": status, "package": pkg})
        for club_idx in rsample(rng, list(range(1, len(pools.CLUBS) + 1)), rng.randint(0, 2)):
            t["club_memberships"].append({"student_id": sid, "club_id": club_idx, "credits": rng.randint(1, 4)})
        if rng.randint(1, 100) <= 60:
            t["growth_plans"].append({"student_id": sid, "semester": sem, "status": "ACTIVE",
                                      "goals_json": {"goals": rsample(rng, _GOALS, 2)}})
        if sem >= 3 and rng.randint(1, 100) <= 50:
            t["growth_plans"].append({"student_id": sid, "semester": sem - 1, "status": "COMPLETED",
                                      "goals_json": {"goals": rsample(rng, _GOALS, 2)}})

    # ---- a few sample workflow records so the UIs are not empty -----------------------------------
    by_key = sorted(students, key=lambda s: sort_key("workflow", s["roll_no"]))
    for i, s in enumerate(by_key[:16]):
        typ = ("LEAVE", "MEDICAL", "BONAFIDE", "NOC")[i % 4]
        created = dt.datetime(2026, 11, 2 + i, 10, 0, tzinfo=UTC)
        approved = i % 3 == 0
        t["requests"].append({"student_id": s["id"], "type": typ, "details": f"{typ.title()} request (sample).",
                              "status": "APPROVED" if approved else "PENDING",
                              "current_approver_role": _APPROVER[typ], "created_at": created,
                              "decided_at": created + dt.timedelta(days=1) if approved else None})
    for i, s in enumerate(by_key[16:26]):
        cat = pools.GRIEVANCE_CATEGORIES[i % 4]
        created = dt.datetime(2026, 11, 5 + i, 11, 30, tzinfo=UTC)
        t["grievances"].append({"student_id": s["id"], "category": cat, "text": _GRIEVANCE_TEXT[cat],
                                "status": ("OPEN", "IN_PROGRESS", "RESOLVED")[i % 3],
                                "sla_due_at": created + dt.timedelta(days=7),
                                "assigned_role": ("MENTOR", "HOD", "ADMIN")[i % 3], "created_at": created})

    # ---- demo accounts: the logins documented in the README ---------------------------------------
    demo_student = min((s for s in students if s["dept_code"] == "CSE" and s["archetype"] == DEMO_STUDENT_ARCHETYPE),
                       key=lambda s: s["roll_no"])
    users = {u["id"]: u for u in t["users"]}
    faculty = {f["id"]: f for f in t["faculty"]}
    users[demo_student["user_id"]]["email"] = DEMO_EMAILS["student"]
    users[faculty[demo_student["mentor_id"]]["user_id"]]["email"] = DEMO_EMAILS["mentor"]
    users[faculty[fac_ids["CSE"][0]]["user_id"]]["email"] = DEMO_EMAILS["hod"]

    # ---- strip helper keys, keep only real columns ------------------------------------------------
    for s in students:
        t["students"].append({k: s[k] for k in ("id", "user_id", "roll_no", "department_id", "semester",
                                                 "section", "cgpa", "prev_cgpa", "backlog_count", "mentor_id")})

    truth_students = [{"roll_no": s["roll_no"], "department": s["dept_code"], "semester": s["semester"],
                       "archetype": s["archetype"], "at_risk": is_at_risk(s["flags"]),
                       "expected_flags": s["flags"]} for s in sorted(students, key=lambda x: x["roll_no"])]
    ground_truth = {
        "meta": {
            "seed": SEED,
            "rules": "docs/SEED_AND_RISK_RULES.md",
            "note": "Expected labels are set when the student is planted, not computed by the risk engine.",
            "student_count": len(truth_students),
            "at_risk_count": sum(1 for x in truth_students if x["at_risk"]),
            "attendance_period_split": PERIOD_SPLIT.isoformat(),
            "attendance_records_per_half": ATT_PER_HALF,
            "period_1_start": P1_START.isoformat(),
            "period_2_start": P2_START.isoformat(),
        },
        "demo_accounts": {
            "student": {"email": DEMO_EMAILS["student"], "roll_no": demo_student["roll_no"]},
            "mentor": {"email": DEMO_EMAILS["mentor"]},
            "hod": {"email": DEMO_EMAILS["hod"], "department": "CSE"},
            "admin": {"email": DEMO_EMAILS["admin"]},
        },
        "students": truth_students,
    }
    return Dataset(t, ground_truth)


def ground_truth_text(ground_truth: dict) -> str:
    """Canonical JSON text of the ground truth (stable ordering, trailing newline)."""
    return json.dumps(ground_truth, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
