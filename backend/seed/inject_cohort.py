"""Inject a fresh at-risk student cohort into the RUNNING database (live judge drill).

    python -m seed.inject_cohort [--count 20] [--tag A] [--out PATH]

Adds students with roll numbers INJ<tag>001.. whose attendance, marks, CGPA and backlogs are
planted from archetypes, exactly like the base seed, and writes the expected labels to
ground_truth_injected.json. It does NOT touch the base seed and does NOT compute risk flags;
call POST /risk/recompute afterwards (Milestone 5). Re-running REPLACES any earlier injected
cohort (all INJ* students and their data), so it is safe to repeat. A different --tag gives a
different, equally deterministic cohort.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from sqlalchemy import delete, func, insert, select
from sqlalchemy.engine import Connection, Engine

from app.config import get_settings
from app.db import get_engine
from app.models import Base
from app.security.passwords import hash_password
from seed import pools
from seed.dataset import ground_truth_text
from seed.generate_seed import demo_password
from seed.planting import (
    ARCHETYPE_BY_NAME,
    SEED,
    CourseRef,
    expected_flags,
    is_at_risk,
    realise,
    rng_for,
    sort_key,
)

OUT_PATH = Path(__file__).with_name("ground_truth_injected.json")
ROLL_PREFIX = "INJ"

# Mostly at-risk archetypes, plus a few decoys that must NOT be classified at risk.
COHORT_MIX = [
    "att_high", "two_med_att_backlog", "marks_low", "att_drop_high", "two_med_marks_cgpa",
    "backlog_high", "high_plus_med", "two_med_att_marks",          # at risk
    "att_med", "marks_drop", "three_low", "att_watch", "healthy",  # not at risk
]


def _remove_previous(conn: Connection) -> int:
    students = Base.metadata.tables["students"]
    users = Base.metadata.tables["users"]
    rows = conn.execute(select(students.c.id, students.c.user_id).where(students.c.roll_no.like(f"{ROLL_PREFIX}%"))).all()
    ids, user_ids = [r.id for r in rows], [r.user_id for r in rows]
    if ids:
        for table in Base.metadata.sorted_tables:
            if table.name != "students" and "student_id" in table.c:
                conn.execute(delete(table).where(table.c.student_id.in_(ids)))
        conn.execute(delete(students).where(students.c.id.in_(ids)))
        conn.execute(delete(users).where(users.c.id.in_(user_ids)))
    return len(ids)


def run(engine: Engine, count: int = 20, tag: str = "A", out_path: Path | None = OUT_PATH) -> dict:
    if not re.fullmatch(r"[A-Z0-9]{1,6}", tag):
        raise ValueError("tag must be 1 to 6 characters, A-Z and 0-9")
    code_by_name = {name: code for code, _p, name in pools.DEPARTMENTS}
    password_hash = hash_password(demo_password())
    offset = int(sort_key("inject-offset", tag), 16) % len(COHORT_MIX)
    t = Base.metadata.tables

    with engine.begin() as conn:
        removed = _remove_previous(conn)

        dept_ids = {code_by_name[r.name]: r.id for r in conn.execute(select(t["departments"]))}
        codes = [c for c, _p, _n in pools.DEPARTMENTS]
        refs: dict[tuple[int, int], list[CourseRef]] = {}
        for r in conn.execute(select(t["courses"].c.id, t["courses"].c.department_id, t["courses"].c.semester)
                              .order_by(t["courses"].c.id)):
            lst = refs.setdefault((r.department_id, r.semester), [])
            lst.append(CourseRef(r.id, len(lst)))

        # mentor load per department, counted from the database
        f, s = t["faculty"], t["students"]
        loads = {r.id: r.n for r in conn.execute(
            select(f.c.id, func.count(s.c.id).label("n"))
            .select_from(f.outerjoin(s, s.c.mentor_id == f.c.id)).group_by(f.c.id))}
        mentors: dict[int, list] = {}
        for r in conn.execute(select(f.c.id, f.c.department_id, f.c.mentor_capacity)
                              .where(f.c.mentor_capacity > 0).order_by(f.c.id)):
            mentors.setdefault(r.department_id, []).append((r.id, r.mentor_capacity))

        truth, unassigned = [], []
        for i in range(count):
            arch = ARCHETYPE_BY_NAME[COHORT_MIX[(offset + i) % len(COHORT_MIX)]]
            code = codes[i % len(codes)]
            sems = (3, 5, 7) if arch.needs_prev else (1, 3, 5, 7)
            sem = sems[(i // len(codes)) % len(sems)]
            roll = f"{ROLL_PREFIX}{tag}{i + 1:03d}"
            rng = rng_for("inject", tag, roll)
            dept_id = dept_ids[code]
            real = realise(rng, arch.components, sem, refs[(dept_id, sem)],
                           refs[(dept_id, sem - 1)] if sem >= 3 else None)

            open_ = [(fid, cap) for fid, cap in mentors[dept_id] if loads[fid] < cap]
            mentor_id = min(open_, key=lambda m: (loads[m[0]], m[0]))[0] if open_ else None
            if mentor_id is None:
                unassigned.append(roll)
            else:
                loads[mentor_id] += 1

            name = f"{pools.FIRST_NAMES[rng.randint(0, 39)]} {pools.LAST_NAMES[rng.randint(0, 29)]}"
            user_id = conn.execute(insert(t["users"]).returning(t["users"].c.id), {
                "email": f"{roll.lower()}@students.ycce.local", "password_hash": password_hash,
                "role": "STUDENT", "department_id": dept_id, "name": name}).scalar_one()
            student_id = conn.execute(insert(s).returning(s.c.id), {
                "user_id": user_id, "roll_no": roll, "department_id": dept_id, "semester": sem, "section": "A",
                "cgpa": real.cgpa, "prev_cgpa": real.prev_cgpa, "backlog_count": real.backlog_count,
                "mentor_id": mentor_id}).scalar_one()
            conn.execute(insert(t["attendance"]), [{"student_id": student_id, **a} for a in real.attendance])
            conn.execute(insert(t["marks"]), [{"student_id": student_id, **m} for m in real.marks])

            flags = expected_flags(arch.components)
            truth.append({"roll_no": roll, "department": code, "semester": sem, "archetype": arch.name,
                          "at_risk": is_at_risk(flags), "expected_flags": flags})

    ground_truth = {
        "meta": {"seed": SEED, "tag": tag, "rules": "docs/SEED_AND_RISK_RULES.md",
                 "student_count": len(truth), "at_risk_count": sum(1 for x in truth if x["at_risk"]),
                 "replaced_previous_students": removed, "students_without_mentor": unassigned},
        "students": sorted(truth, key=lambda x: x["roll_no"]),
    }
    if out_path is not None:
        out_path.write_text(ground_truth_text(ground_truth), encoding="utf-8")
    return ground_truth


def main() -> int:
    parser = argparse.ArgumentParser(description="Inject a fresh at-risk cohort for the live drill.")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--tag", default="A", help="cohort tag, 1-6 chars A-Z0-9 (default A)")
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    args = parser.parse_args()
    if get_settings().app_env.lower() == "production":
        print("Refusing to run: APP_ENV=production.", file=sys.stderr)
        return 2
    if not 1 <= args.count <= 200:
        print("--count must be between 1 and 200", file=sys.stderr)
        return 2
    gt = run(get_engine(), args.count, args.tag, args.out)
    m = gt["meta"]
    print(f"Injected {m['student_count']} students ({m['at_risk_count']} expected at risk), tag {args.tag}. "
          f"Replaced {m['replaced_previous_students']} earlier injected students.")
    if m["students_without_mentor"]:
        print(f"WARNING: no mentor capacity left for: {', '.join(m['students_without_mentor'])}")
    print(f"Expected labels written to {args.out}")
    print("Next: POST /api/v1/risk/recompute (available from Milestone 5).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
