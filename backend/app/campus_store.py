"""Self-contained storage for the Zero Mile add-on (document catalogue + requests).

It uses its OWN small SQLite file (storage/campus.db), so it never touches your
existing models, migrations or database. Delete the file any time to reset it.
"""
from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent / "storage"
DOC_DIR = ROOT / "documents"
DB_PATH = ROOT / "campus.db"

# What a student may formally ask the college office for.
REQUESTABLE = [
    "Bonafide Certificate",
    "No-Objection Certificate (NOC)",
    "Official Transcript",
    "Fee Receipt (Duplicate)",
    "ID Card Reissue",
    "Character Certificate",
]
STATUSES = ("submitted", "in_review", "ready", "rejected")

# SAMPLE catalogue. Replace titles/files with your real university documents.
# (id, title, category, description, filename, keywords)
SEED = [
    ("academic-calendar", "Academic Calendar", "Academics",
     "Semester start and end, exam windows and holidays.", "academic-calendar.txt",
     "calendar dates semester exam holiday schedule term"),
    ("exam-timetable", "Examination Timetable", "Academics",
     "Subject-wise exam dates and halls.", "exam-timetable.txt",
     "exam timetable schedule hall ticket paper date"),
    ("syllabus-booklet", "Syllabus Booklet", "Academics",
     "Course outcomes and unit-wise syllabus for every branch.", "syllabus-booklet.txt",
     "syllabus subjects units course curriculum branch"),
    ("fee-structure", "Fee Structure", "Finance",
     "Tuition, exam and other fee heads with payment modes.", "fee-structure.txt",
     "fee fees tuition payment pay dues receipt"),
    ("scholarship-guide", "Scholarship Guide", "Finance",
     "Scholarships available, eligibility and how to apply.", "scholarship-guide.txt",
     "scholarship financial aid stipend eligibility apply"),
    ("hostel-rules", "Hostel Rules and Regulations", "Campus Life",
     "Allotment, timings, visitors and conduct in the hostel.", "hostel-rules.txt",
     "hostel room warden mess timing visitors accommodation"),
    ("anti-ragging", "Anti-Ragging Undertaking", "Policies",
     "Policy, penalties and the undertaking every student signs.", "anti-ragging.txt",
     "ragging policy undertaking safety complaint discipline"),
    ("internship-noc-form", "Internship NOC Request Form", "Forms",
     "Form to get college permission for an external internship.", "internship-noc-form.txt",
     "internship noc permission company letter training"),
    ("bonafide-form", "Bonafide Application Form", "Forms",
     "Form for a bonafide certificate for banks, passports or scholarships.", "bonafide-form.txt",
     "bonafide certificate form bank passport proof student"),
    ("placement-brochure", "Training and Placement Brochure", "Career",
     "Recruiters, packages, eligibility and the placement process.", "placement-brochure.txt",
     "placement job recruiter campus drive package career training"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
    description TEXT NOT NULL, filename TEXT NOT NULL, keywords TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT, student_ref TEXT NOT NULL,
    doc_type TEXT NOT NULL, purpose TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'submitted',
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_requests_student ON requests(student_ref);
"""

_ready = False
_lock = threading.Lock()


def ensure_ready() -> None:
    """Create folders, tables and sample data once per process (thread-safe)."""
    global _ready
    if _ready:
        return
    with _lock:
        if _ready:
            return
        DOC_DIR.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(DB_PATH)
        try:
            con.executescript(SCHEMA)
            if con.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 0:
                con.executemany("INSERT INTO documents VALUES (?,?,?,?,?,?)", SEED)
            con.commit()
        finally:
            con.close()
        for _id, title, *_rest, filename, _kw in SEED:
            path = DOC_DIR / filename
            if not path.exists():
                path.write_text(
                    f"{title}\n\nSAMPLE FILE. Replace this with the real document "
                    f"(keep the same file name in storage/documents/).\n",
                    encoding="utf-8",
                )
        _ready = True


@contextmanager
def _db():
    ensure_ready()
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- documents ----------
def all_documents() -> list[dict]:
    with _db() as con:
        return [dict(r) for r in con.execute("SELECT * FROM documents ORDER BY title")]


def get_document(doc_id: str) -> Optional[dict]:
    with _db() as con:
        row = con.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    return dict(row) if row else None


def categories() -> list[str]:
    with _db() as con:
        return [r[0] for r in con.execute("SELECT DISTINCT category FROM documents ORDER BY 1")]


_WORD = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "for", "how", "where", "what", "can", "get", "need", "want", "with",
         "from", "please", "some", "give", "show", "find", "about", "you", "are", "have", "does"}


def _score(doc: dict, tokens: list[str]) -> int:
    title, kw, desc = doc["title"].lower(), doc["keywords"].lower(), doc["description"].lower()
    return sum((3 if t in title else 0) + (2 if t in kw else 0) + (1 if t in desc else 0) for t in tokens)


def search_documents(q: str = "", category: Optional[str] = None, limit: int = 30,
                     require_match: bool = False) -> list[dict]:
    """Tiny keyword ranker: title hits count 3, keyword hits 2, description hits 1."""
    docs = all_documents()
    if category:
        docs = [d for d in docs if d["category"].lower() == category.lower()]
    tokens = [t for t in _WORD.findall(q.lower()) if len(t) > 2 and t not in _STOP]
    if not tokens:
        return [] if require_match else docs[:limit]
    ranked = sorted(((s, d) for d in docs if (s := _score(d, tokens)) > 0),
                    key=lambda x: (-x[0], x[1]["title"]))
    return [d for _, d in ranked][:limit]


# ---------- requests ----------
def create_request(student_ref: str, doc_type: str, purpose: str) -> dict:
    now = _now()
    with _db() as con:
        cur = con.execute(
            "INSERT INTO requests (student_ref, doc_type, purpose, status, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?)", (student_ref, doc_type, purpose, "submitted", now, now))
        row = con.execute("SELECT * FROM requests WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_requests(student_ref: str) -> list[dict]:
    with _db() as con:
        rows = con.execute("SELECT * FROM requests WHERE student_ref = ? ORDER BY id DESC LIMIT 50",
                           (student_ref,)).fetchall()
    return [dict(r) for r in rows]


def update_request_status(request_id: int, status: str) -> Optional[dict]:
    with _db() as con:
        con.execute("UPDATE requests SET status = ?, updated_at = ? WHERE id = ?",
                    (status, _now(), request_id))
        row = con.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()
    return dict(row) if row else None
