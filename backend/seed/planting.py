"""Planted student archetypes and the generator that realises them as concrete data.

HOW GROUND TRUTH STAYS INDEPENDENT OF THE RISK ENGINE
-----------------------------------------------------
Each student is assigned an *archetype* (a recipe). Each recipe names, per risk kind, a *variant*
such as ATTENDANCE=b_drop_15. The expected flag of every variant is written down below in the
label tables (ATT, MARKS, CGPA, BACKLOG) BY HAND, from docs/SEED_AND_RISK_RULES.md. The generator
then builds numbers that realise the variant. The risk engine is never called here, so the
expected labels cannot be copied from the engine's output. A test re-derives the labels from the
generated numbers with a separate oracle to catch generator mistakes.

PORTABILITY: only random.Random(int).random()/randint()/uniform() are used. Shuffles and samples
are done with the helpers below (Fisher-Yates on randint) so results do not depend on the Python
version. Every student draws from its own RNG derived from (SEED, tag, roll number), so results
do not depend on iteration order.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import math
import random
from dataclasses import dataclass, field
from decimal import Decimal

SEED = 20261218

# ---- Calendar of the (fictional) current odd semester ------------------------------------------
P1_START = dt.date(2026, 8, 3)   # first half: 8 weekly sessions per course, 2026-08-03 .. 2026-09-25
P2_START = dt.date(2026, 10, 5)  # second half: 8 weekly sessions per course, 2026-10-05 .. 2026-11-27
PERIOD_SPLIT = dt.date(2026, 10, 1)  # attendance on/after this date belongs to the second half
SESSIONS_PER_HALF = 8
COURSES_PER_SEM = 5
ATT_PER_HALF = SESSIONS_PER_HALF * COURSES_PER_SEM  # 40 records per half, 80 per semester

INTERNALS_PER_COURSE = 2
INTERNAL_MAX = 20
INTERNAL_RECORDS = COURSES_PER_SEM * INTERNALS_PER_COURSE  # 10
INTERNAL_TOTAL_MAX = INTERNAL_RECORDS * INTERNAL_MAX       # 200

# ---- Expected-label tables (written by hand from the rules document) ----------------------------
ATT = {"ok": None, "watch": "LOW", "med": "MED", "high": "HIGH", "drop_high": "HIGH",
       "b_75": "LOW", "b_below_75": "MED", "b_80": None, "b_60": "MED", "b_below_60": "HIGH",
       "b_drop_15": None, "b_drop_over": "HIGH"}
MARKS = {"ok": None, "low": "HIGH", "drop_med": "MED", "watch": "LOW", "b_40": "LOW",
         "b_below_40": "HIGH", "b_45": None, "b_decl_20": None, "b_decl_over": "MED"}
CGPA = {"ok": None, "med": "MED", "watch": "LOW", "b_05": "MED", "b_049": "LOW", "b_03": "LOW"}
BACKLOG = {"ok": None, "low": "LOW", "med": "MED", "high": "HIGH", "b_1": "LOW", "b_2": "MED"}
TABLES = {"attendance": ("ATTENDANCE", ATT), "marks": ("MARKS", MARKS),
          "cgpa": ("CGPA", CGPA), "backlog": ("BACKLOG", BACKLOG)}

# Variants that need the previous semester's data, so only students in semester 3+ can carry them.
_NEEDS_PREV = {("marks", "drop_med"), ("marks", "b_decl_20"), ("marks", "b_decl_over")} | {
    ("cgpa", v) for v in CGPA if v != "ok"
}


@dataclass(frozen=True)
class Archetype:
    name: str
    components: dict = field(default_factory=dict)  # kind -> variant (missing kinds are "ok")
    count: int = 0

    @property
    def needs_prev(self) -> bool:
        return any((k, v) in _NEEDS_PREV for k, v in self.components.items())

    def variant(self, kind: str) -> str:
        return self.components.get(kind, "ok")


def expected_flags(components: dict) -> dict[str, str]:
    """{KIND: severity} for every variant that raises a flag. Hand-written labels, no engine call."""
    out = {}
    for key, (kind, table) in TABLES.items():
        sev = table[components.get(key, "ok")]
        if sev:
            out[kind] = sev
    return out


def is_at_risk(flags: dict[str, str]) -> bool:
    """At risk = any HIGH flag, or two or more MED flags. LOW flags never count."""
    return "HIGH" in flags.values() or sum(1 for s in flags.values() if s == "MED") >= 2


A = Archetype
HEALTHY = A("healthy")
ARCHETYPES: tuple[Archetype, ...] = (
    # single-kind archetypes
    A("att_watch", {"attendance": "watch"}, 6), A("att_med", {"attendance": "med"}, 8),
    A("att_high", {"attendance": "high"}, 6), A("att_drop_high", {"attendance": "drop_high"}, 6),
    A("marks_low", {"marks": "low"}, 6), A("marks_drop", {"marks": "drop_med"}, 8),
    A("marks_watch", {"marks": "watch"}, 5), A("cgpa_med", {"cgpa": "med"}, 8),
    A("cgpa_watch", {"cgpa": "watch"}, 4), A("backlog_low", {"backlog": "low"}, 5),
    A("backlog_med", {"backlog": "med"}, 6), A("backlog_high", {"backlog": "high"}, 4),
    # combinations
    A("two_med_att_backlog", {"attendance": "med", "backlog": "med"}, 6),
    A("two_med_marks_cgpa", {"marks": "drop_med", "cgpa": "med"}, 6),
    A("two_med_att_marks", {"attendance": "med", "marks": "drop_med"}, 4),
    A("three_low", {"attendance": "watch", "marks": "watch", "backlog": "low"}, 5),
    A("high_plus_med", {"attendance": "high", "backlog": "med"}, 4),
    A("med_plus_low", {"attendance": "med", "cgpa": "watch"}, 4),
    # exact-boundary archetypes (2 students each)
    A("b_att_75", {"attendance": "b_75"}, 2), A("b_att_below_75", {"attendance": "b_below_75"}, 2),
    A("b_att_80", {"attendance": "b_80"}, 2), A("b_att_60", {"attendance": "b_60"}, 2),
    A("b_att_below_60", {"attendance": "b_below_60"}, 2), A("b_drop_15", {"attendance": "b_drop_15"}, 2),
    A("b_drop_over", {"attendance": "b_drop_over"}, 2), A("b_marks_40", {"marks": "b_40"}, 2),
    A("b_marks_below_40", {"marks": "b_below_40"}, 2), A("b_marks_45", {"marks": "b_45"}, 2),
    A("b_marks_decl_20", {"marks": "b_decl_20"}, 2), A("b_marks_decl_over", {"marks": "b_decl_over"}, 2),
    A("b_cgpa_05", {"cgpa": "b_05"}, 2), A("b_cgpa_049", {"cgpa": "b_049"}, 2),
    A("b_cgpa_03", {"cgpa": "b_03"}, 2), A("b_backlog_1", {"backlog": "b_1"}, 2),
    A("b_backlog_2", {"backlog": "b_2"}, 2),
)
ARCHETYPE_BY_NAME = {a.name: a for a in (HEALTHY, *ARCHETYPES)}


# ---- Portable randomness helpers ----------------------------------------------------------------
def _digest(*parts) -> bytes:
    return hashlib.sha256(":".join(str(p) for p in (SEED, *parts)).encode("utf-8")).digest()


def rng_for(*parts) -> random.Random:
    return random.Random(int.from_bytes(_digest(*parts), "big"))


def sort_key(*parts) -> str:
    """Stable pseudo-random ordering key (use instead of shuffling)."""
    return _digest(*parts).hex()


def rshuffle(rng: random.Random, items: list) -> list:
    out = list(items)
    for i in range(len(out) - 1, 0, -1):
        j = rng.randint(0, i)
        out[i], out[j] = out[j], out[i]
    return out


def rsample(rng: random.Random, items: list, k: int) -> list:
    return rshuffle(rng, items)[:k]


# ---- Realisation --------------------------------------------------------------------------------
@dataclass(frozen=True)
class CourseRef:
    id: int
    pos: int  # position 0..4 of the course inside its (department, semester)


@dataclass
class Realised:
    cgpa: Decimal | None
    prev_cgpa: Decimal | None
    backlog_count: int
    attendance: list[dict]  # {"course_id", "date", "present"}
    marks: list[dict]       # {"course_id", "exam_type", "exam_no", "score", "max_score"}


def _split(rng, total: int) -> tuple[int, int]:
    p1 = total // 2 + rng.randint(-2, 2)
    p1 = max(total - ATT_PER_HALF, min(ATT_PER_HALF, total, p1))
    return p1, total - p1  # |p1 - p2| <= 5 sessions, i.e. at most a 12.5 point drop


def _att_counts(rng, v: str) -> tuple[int, int]:
    """Present sessions (out of 40) in the first and second half."""
    if v == "ok":
        return rng.randint(34, 39), rng.randint(34, 39)          # overall >= 85%, drop <= 12.5
    if v == "watch":
        return _split(rng, rng.randint(60, 63))                  # overall 75.0% .. 78.75%
    if v == "med":
        return _split(rng, rng.randint(52, 59))                  # overall 65.0% .. 73.75%
    if v == "high":
        return _split(rng, rng.randint(30, 46))                  # overall 37.5% .. 57.5%
    if v == "drop_high":
        p1 = rng.randint(37, 40)
        p2 = rng.randint(max(24, 64 - p1), p1 - 7)               # drop >= 17.5 points, overall >= 80%
        return p1, p2
    exact = {"b_75": (30, 30), "b_below_75": (29, 30), "b_80": (32, 32), "b_60": (24, 24),
             "b_below_60": (24, 23), "b_drop_15": (36, 30), "b_drop_over": (36, 29)}
    return exact[v]


def _marks_totals(rng, v: str, has_prev: bool) -> tuple[int, int | None]:
    """(current total, previous total or None), each out of 200 internal marks."""
    if v == "ok":
        if has_prev:
            prev = rng.randint(120, 180)
            cur = max(110, min(196, round(prev * rng.uniform(0.93, 1.07))))
            return cur, prev
        return rng.randint(120, 190), None
    if v == "low":
        return rng.randint(40, 78), (rng.randint(100, 160) if has_prev else None)
    if v == "drop_med":
        prev = rng.randint(140, 170)
        lo, hi = math.ceil(prev * 0.22), min(math.floor(prev * 0.38), prev - 100)
        return prev - rng.randint(lo, hi), prev
    if v == "b_decl_20":
        return 120, 150   # (150 - 120) / 150 = exactly 20%
    if v == "b_decl_over":
        return 119, 150   # 20.67%
    cur = {"watch": rng.randint(80, 89), "b_40": 80, "b_below_40": 79, "b_45": 90}[v]
    return cur, (cur + rng.randint(0, 9) if has_prev else None)


def _cgpa_pair(rng, v: str, has_prev: bool) -> tuple[Decimal | None, Decimal | None]:
    """(current, previous) CGPA as exact 2-decimal values."""
    if not has_prev:
        return None, None
    if v == "ok":
        prev = rng.randint(600, 900)
        cur = max(0, min(1000, prev + rng.randint(-20, 30)))  # dip never exceeds 0.20
    elif v == "med":
        prev = rng.randint(700, 900)
        cur = prev - rng.randint(50, 120)
    elif v == "watch":
        prev = rng.randint(700, 900)
        cur = prev - rng.randint(30, 49)
    else:
        prev, cur = {"b_05": (800, 750), "b_049": (800, 751), "b_03": (800, 770)}[v]
    return Decimal(cur).scaleb(-2), Decimal(prev).scaleb(-2)


def _backlogs(rng, v: str) -> int:
    fixed = {"ok": 0, "low": 1, "b_1": 1, "b_2": 2}
    if v in fixed:
        return fixed[v]
    return rng.randint(2, 3) if v == "med" else rng.randint(4, 6)  # "med" / "high"


def _distribute(rng, total: int, n: int, cap: int) -> list[int]:
    """n integers in [0, cap] that sum to exactly total."""
    assert 0 <= total <= n * cap
    base, rem = divmod(total, n)
    vals = [base + (1 if i < rem else 0) for i in range(n)]
    for _ in range(n * 2):
        i, j = rng.randint(0, n - 1), rng.randint(0, n - 1)
        d = rng.randint(0, 3)
        if i != j and vals[i] - d >= 0 and vals[j] + d <= cap:
            vals[i] -= d
            vals[j] += d
    return rshuffle(rng, vals)


def _internal_rows(rng, courses: list[CourseRef], total: int) -> list[dict]:
    scores = _distribute(rng, total, INTERNAL_RECORDS, INTERNAL_MAX)
    rows, k = [], 0
    for c in courses:
        for exam_no in range(1, INTERNALS_PER_COURSE + 1):
            rows.append({"course_id": c.id, "exam_type": "INTERNAL", "exam_no": exam_no,
                         "score": Decimal(scores[k]), "max_score": Decimal(INTERNAL_MAX)})
            k += 1
    return rows


def realise(rng, components: dict, semester: int, cur_courses: list[CourseRef],
            prev_courses: list[CourseRef] | None) -> Realised:
    """Build the concrete attendance, marks, CGPA and backlog numbers for one student."""
    has_prev = semester >= 3
    v = {k: components.get(k, "ok") for k in TABLES}
    if not has_prev and any((k, x) in _NEEDS_PREV for k, x in v.items()):
        raise ValueError("archetype needs previous-semester data but the student is in semester 1")
    if len(cur_courses) != COURSES_PER_SEM or (has_prev and len(prev_courses or []) != COURSES_PER_SEM):
        raise ValueError("each semester must have exactly 5 courses")

    # attendance: choose which of the 40 sessions of each half were missed
    p1, p2 = _att_counts(rng, v["attendance"])
    slots = [(c, w) for c in cur_courses for w in range(SESSIONS_PER_HALF)]
    attendance = []
    for p, start in ((p1, P1_START), (p2, P2_START)):
        absent = set(rsample(rng, list(range(ATT_PER_HALF)), ATT_PER_HALF - p))
        for idx, (c, w) in enumerate(slots):
            attendance.append({"course_id": c.id, "date": start + dt.timedelta(days=7 * w + c.pos),
                               "present": idx not in absent})

    # marks: current-semester internals, plus previous-semester internals and external exams
    cur_total, prev_total = _marks_totals(rng, v["marks"], has_prev)
    marks = _internal_rows(rng, cur_courses, cur_total)
    if has_prev:
        marks += _internal_rows(rng, prev_courses, prev_total)
        pct = round(prev_total * 100 / INTERNAL_TOTAL_MAX)
        for c in prev_courses:
            score = max(0, min(100, pct + rng.randint(-8, 8)))
            marks.append({"course_id": c.id, "exam_type": "EXTERNAL", "exam_no": 1,
                          "score": Decimal(score), "max_score": Decimal(100)})

    cgpa, prev_cgpa = _cgpa_pair(rng, v["cgpa"], has_prev)
    return Realised(cgpa, prev_cgpa, _backlogs(rng, v["backlog"]), attendance, marks)
