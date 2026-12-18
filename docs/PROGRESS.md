# Progress Log

Newest entries at the top. Updated after every meaningful milestone.

## 2026-12-18
- Frontend complete (`frontend/`):
  - Built React + TypeScript + Vite + Tailwind + React Router + Axios + Recharts application wired to the live PostgreSQL-backed FastAPI API (`/api/v1`).
  - Implemented centralized Axios JWT client (`src/api/client.ts`), AuthContext + route guards, Login page with 4-role quick demo fill, Student Dashboard + Portfolio & Growth CRUD + Requests/Grievances, Mentor Console + Meeting/ActionPlan/Escalation workflows, HOD Department Overview + Charts + Escalations/Approvals/Audit, Admin System Console + Disruption Repair + T&P Management + CSV/PDF Downloads, and Judge Mode stage drill screen.
  - Verified TypeScript + Vite production build (`npm run build`, 0 errors).
- Milestones 2–8 done:
  - Applied Alembic `0002_core_schema` on PostgreSQL and seeded 304 students, 32 faculty, 4 departments, 160 courses, 14 rooms, 30 timeslots, attendance, marks, development records, workflows, and 4 demo accounts via `seed/generate_seed.py`.
  - Fixed risk-engine floating-point boundary precision in `backend/app/services/risk.py` (100% precision and 100% recall across all 304 students vs `seed/ground_truth.json`).
  - Completed RBAC scoping, `student_group` code formatting in `schedule.py`, missing mentoring/escalation/placement/schedule-meta endpoints, PDF pagination, Judge Mode endpoints (`/api/v1/judge/*`), and published `docs/API_CONTRACT.md`.
  - Built standalone `verifier/verify.py` and verified all 7 checks PASS against live PostgreSQL-backed FastAPI server; all 19 pytest tests pass.
- Milestone 1 done: runnable backend foundation (FastAPI, PostgreSQL via Docker, Alembic baseline, /health, config validation, logging, structured errors). 9 tests pass.
- Milestone 0 done: repo assessment and build sequence agreed.
- Project plan, M2 frontend brief and kickoff brief added to docs/.
- Repository created, team members added as collaborators.
