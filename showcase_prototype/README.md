# CTRL_FREAKS ED-04 — Judge Showcase Prototype

A self-contained, locally runnable demonstration of the core ED-04 flows. It uses FastAPI + SQLite and synthetic data so the team can launch it without Docker/PostgreSQL setup. **This is a showcase prototype, not the final production architecture.** The main project plan still requires PostgreSQL, the full existing SQLAlchemy schema, production-grade JWT/password handling, and the standalone verifier.

## Run

```bash
cd showcase_prototype
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
```

Open http://127.0.0.1:8000. API docs: http://127.0.0.1:8000/docs.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@ycce.edu | Demo@12345 |
| HOD | hod@ycce.edu | Demo@12345 |
| Mentor | mentor@ycce.edu | Demo@12345 |
| Student | student@ycce.edu | Demo@12345 |

The directory also contains 60 synthetic student records. The Student demo account is also the first seeded student profile. Other student accounts are `s002@student.ycce.edu` through `s060@student.ycce.edu`, password `Student@123`.

## Judge flow

1. Sign in as Admin.
2. Click **Allocate mentors**.
3. Click **Recompute risk flags**.
4. Click **Generate timetable**.
5. Click **Simulate room outage**; inspect the returned moved-class count.
6. Click **Run integrity check**; the browser independently checks room/faculty/group collisions and room capacity.
7. Review the audit activity and student risk table.
8. Sign out and sign in as Student, Mentor, or HOD to show role-scoped views.

## Prototype limitations — disclose accurately

- SQLite local demo database; not the PostgreSQL production target.
- Demo token is HMAC-signed with a local development secret; replace with the project's JWT setup before deployment.
- Synthetic student data only. No real student records should be entered.
- Demo workflow is intentionally narrower than all modules in `PROJECT_PLAN.md` (e.g. document requests, grievance SLA, portfolio CRUD, PDFs are not implemented here).
- The timetable demo uses a bounded deterministic backtracking search over its seeded sample dataset; it is not a general-purpose university timetabling solver.
