"""Notifications + timetable publishing for the Zero Mile add-on.

Other modules (leave approvals, results...) only need ONE call:

    from app import campus_notices
    campus_notices.notify(student_id, "leave", "Leave request approved", "Approved by your mentor.", tone="ok")

audience is either "all" (every student) or one user's id as a string.
"""
from __future__ import annotations

import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from app import campus_store as store

CATEGORIES = ("exam", "assignment", "competition", "meeting", "announcement", "leave", "result")
STAFF_CATEGORIES = ("exam", "assignment", "competition", "meeting", "announcement")
TONES = ("info", "ok", "bad")

SCHEMA = """
CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audience TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    due_at TEXT,
    created_at TEXT NOT NULL,
    created_by TEXT NOT NULL DEFAULT 'system',
    tone TEXT NOT NULL DEFAULT 'info'
);
CREATE INDEX IF NOT EXISTS idx_notices_audience ON notices(audience, created_at);
CREATE TABLE IF NOT EXISTS notice_reads (
    notice_id INTEGER NOT NULL,
    user_ref TEXT NOT NULL,
    PRIMARY KEY (notice_id, user_ref)
);
CREATE TABLE IF NOT EXISTS timetables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    department TEXT NOT NULL,
    title TEXT NOT NULL,
    original_name TEXT NOT NULL,
    size INTEGER NOT NULL,
    uploaded_by TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'current'
);
"""

_ready = False
_lock = threading.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def ensure_ready() -> None:
    global _ready
    if _ready:
        return
    store.ensure_ready()  # the documents table must exist first
    with _lock:
        if _ready:
            return
        con = sqlite3.connect(store.DB_PATH, timeout=10)
        try:
            con.executescript(SCHEMA)
            if con.execute("SELECT COUNT(*) FROM notices").fetchone()[0] == 0:
                now = _now()
                # SAMPLE notices for every student. Dates are relative to the first run.
                samples = [
                    ("all", "exam", "Mid-semester exams begin soon",
                     "Carry your ID card and hall ticket. Check the Examination Timetable in the Document Vault.",
                     _iso(now + timedelta(days=5)), _iso(now - timedelta(hours=6)), "system", "info"),
                    ("all", "assignment", "Assignment due: DBMS ER diagram",
                     "Submit through your faculty's usual channel before the deadline.",
                     _iso(now + timedelta(days=2)), _iso(now - timedelta(hours=20)), "system", "info"),
                    ("all", "competition", "Inter-college hackathon registrations close",
                     "Teams of up to 4. Register with the Training and Placement cell.",
                     _iso(now + timedelta(days=9)), _iso(now - timedelta(days=1)), "system", "info"),
                    ("all", "announcement", "Library timings changed this week",
                     "The library will close at 6 pm on weekdays until further notice.",
                     None, _iso(now - timedelta(hours=2)), "system", "info"),
                ]
                con.executemany(
                    "INSERT INTO notices (audience,category,title,body,due_at,created_at,created_by,tone)"
                    " VALUES (?,?,?,?,?,?,?,?)", samples)
            con.commit()
        finally:
            con.close()
        _ready = True


@contextmanager
def _db():
    ensure_ready()
    con = sqlite3.connect(store.DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


# ---------------- notifications ----------------
def notify(audience: str, category: str, title: str, body: str = "", due_at: Optional[str] = None,
           created_by: str = "system", tone: str = "info") -> dict:
    if category not in CATEGORIES:
        raise ValueError(f"category must be one of {CATEGORIES}")
    if tone not in TONES:
        tone = "info"
    with _db() as con:
        cur = con.execute(
            "INSERT INTO notices (audience,category,title,body,due_at,created_at,created_by,tone)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (audience, category, title[:120], body[:600], due_at, _iso(_now()), created_by, tone))
        row = con.execute("SELECT * FROM notices WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def list_for(user_ref: str, limit: int = 100) -> list[dict]:
    with _db() as con:
        rows = con.execute(
            """SELECT n.*, EXISTS(SELECT 1 FROM notice_reads r
                                  WHERE r.notice_id = n.id AND r.user_ref = ?) AS is_read
               FROM notices n WHERE n.audience IN ('all', ?)
               ORDER BY n.created_at DESC, n.id DESC LIMIT ?""",
            (user_ref, user_ref, limit)).fetchall()
    return [{**{k: r[k] for k in r.keys() if k != "is_read"}, "read": bool(r["is_read"])} for r in rows]


def unread_count(user_ref: str) -> int:
    with _db() as con:
        return con.execute(
            """SELECT COUNT(*) FROM notices n WHERE n.audience IN ('all', ?)
               AND NOT EXISTS (SELECT 1 FROM notice_reads r WHERE r.notice_id = n.id AND r.user_ref = ?)""",
            (user_ref, user_ref)).fetchone()[0]


def mark_read(user_ref: str, ids: list[int], mark_all: bool = False) -> None:
    sql = ("INSERT OR IGNORE INTO notice_reads (notice_id, user_ref) "
           "SELECT id, ? FROM notices WHERE audience IN ('all', ?)")
    with _db() as con:
        if mark_all:
            con.execute(sql, (user_ref, user_ref))
        else:  # a student can only mark notices that are actually addressed to them
            con.executemany(sql + " AND id = ?", [(user_ref, user_ref, i) for i in ids[:200]])


# ---------------- timetables ----------------
def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:24] or "dept"


def publish_timetable(department: str, title: str, original_name: str, ext: str, data: bytes,
                      uploader: str) -> dict:
    """Save the file, list it in the Document Vault, retire the old one, notify students."""
    ensure_ready()
    token = uuid.uuid4().hex[:8]
    slug = _slug(department)
    doc_id = f"timetable-{slug}-{token}"
    stored = f"{doc_id}{ext}"
    (store.DOC_DIR / stored).write_bytes(data)
    now = _iso(_now())
    with _db() as con:
        for old in con.execute(
                "SELECT id, doc_id FROM timetables WHERE department = ? COLLATE NOCASE AND status = 'current'",
                (department,)).fetchall():
            con.execute("DELETE FROM documents WHERE id = ?", (old["doc_id"],))
            con.execute("UPDATE timetables SET status = 'replaced' WHERE id = ?", (old["id"],))
        con.execute(
            "INSERT INTO documents (id,title,category,description,filename,keywords) VALUES (?,?,?,?,?,?)",
            (doc_id, title, "Timetables", f"{department} class timetable. Original file: {original_name}.",
             stored, f"timetable time table schedule class lecture lab {department.lower()}"))
        cur = con.execute(
            "INSERT INTO timetables (doc_id,department,title,original_name,size,uploaded_by,uploaded_at,status)"
            " VALUES (?,?,?,?,?,?,?,'current')",
            (doc_id, department, title, original_name, len(data), uploader, now))
        row = dict(con.execute("SELECT * FROM timetables WHERE id = ?", (cur.lastrowid,)).fetchone())
    # Notify AFTER the transaction above is committed, or SQLite would lock itself.
    notify("all", "announcement", f"New timetable: {department}",
           "Find it in the Document Vault under Timetables.", created_by=uploader)
    return row


def list_timetables(limit: int = 50) -> list[dict]:
    with _db() as con:
        return [dict(r) for r in con.execute("SELECT * FROM timetables ORDER BY id DESC LIMIT ?", (limit,))]


def withdraw_timetable(timetable_id: int) -> bool:
    with _db() as con:
        row = con.execute("SELECT doc_id FROM timetables WHERE id = ? AND status = 'current'",
                          (timetable_id,)).fetchone()
        if not row:
            return False
        con.execute("DELETE FROM documents WHERE id = ?", (row["doc_id"],))
        con.execute("UPDATE timetables SET status = 'withdrawn' WHERE id = ?", (timetable_id,))
    return True
