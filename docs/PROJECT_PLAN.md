# ED-04 Project Plan and Handoff Brief

YCCE HACKumbh 2026, Problem ED-04: YCCE student development and mentor-mentee ERP platform.
Team: CTRL_FREAKS. M1 = backend/verifier/tests (Python). M2 = frontend.
Event window: 18 to 19 Dec 2026. Keep scope tight, build in the priority order below.

> **For any LLM or teammate picking this up:** read this whole file first. It contains the
> problem, hard rules, stack, architecture, data model, API contract, work split and build order.
> Do not change the stack or contract without telling both members.

---

## 1. Problem in one paragraph

Build a campus ERP that does more than record-keeping. It must run a structured mentor-mentee
scheme (allocation with load caps, meeting logs, action plans, escalation), raise automated
early-warning risk flags, generate conflict-free timetables and repair them after a live
disruption, track holistic student development, run campus workflows (leave, bonafide, NOC,
grievance with SLA), and enforce strict role-based access for 4 roles: **Student, Faculty
Mentor, HOD, Admin/T&P**.

## 2. Hard rules (violating any = fail)

1. **0 hard-constraint violations** in timetable (no room clash, no faculty clash, no student-group clash) and no mentor above load cap (15 to 20 mentees per mentor).
2. **Deterministic engine only.** An LLM must NOT do scheduling, allocation or RBAC logic.
3. **Real relational DB (PostgreSQL)** behind an auditable REST API. No mock data layer, no localStorage-only frontend.
4. **RBAC must not leak data** across Student, Faculty Mentor, HOD, Admin/T&P.
5. **Live stage test:** judges inject (a) an unseen timetable disruption (room or faculty outage) and (b) a fresh at-risk student cohort. The platform must repair the timetable with 0 conflicts, raise correct risk flags, and keep access correct for all 4 roles, within the stage slot.
6. **Mandatory verifier script** that checks: 0 timetable conflicts, mentor-load limits, RBAC enforcement, risk-flag accuracy vs a seeded ground truth.

## 3. Judging rubric (100 points)

| Criterion | Pts |
|---|---|
| Mentor-mentee engine and early-warning risk detection (allocation, meeting logs, action plans, escalation, accurate flags vs seeded ground truth) | 25 |
| Holistic development modules (skills, portfolio, placement readiness, club credits, semester growth plans, end to end) | 25 |
| Deterministic scheduling, disruption recovery, data integrity (0 hard violations, verified live repair, DB-backed API) | 20 |
| Role-based access, auditable workflows, systems engineering (RBAC across 4 roles, clean API, reproducible verifier) | 15 |
| Multi-role UX, reporting, live demo (dashboard per role, CSV/PDF reports, smooth demo) | 15 |

## 4. Stack (locked)

| Layer | Choice |
|---|---|
| Database | PostgreSQL 15+ |
| Backend | Python 3.11+, FastAPI, SQLAlchemy, Alembic (or plain SQL migrations), Pydantic |
| Auth | JWT (login returns token with `role`), password hashing with bcrypt |
| Scheduler | Pure Python constraint solver (greedy + backtracking). OR-Tools CP-SAT is optional if time permits |
| Risk engine | Rule-based scoring in Python (thresholds in a config file) |
| Frontend | React (Vite) + Tailwind, React Router, Axios, Recharts |
| Reports | CSV via backend, PDF via backend (reportlab or weasyprint) |
| Verifier | Standalone `verifier/verify.py`, runs against the live DB and API |
| Testing | pytest for backend and verifier |
| Version control | GitHub public repo, small frequent commits, branch per member, PR into `main` |

## 5. Repo layout

```
.
├── README.md
├── docs/
│   ├── PROJECT_PLAN.md        # this file
│   ├── PROGRESS.md            # timestamped log
│   ├── TASKS.md               # live task board
│   └── API_CONTRACT.md        # created by M1 in step 2, M2 builds against it
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py          # DB URL, JWT secret, risk thresholds (env based)
│   │   ├── db.py
│   │   ├── models/            # SQLAlchemy models
│   │   ├── schemas/           # Pydantic models
│   │   ├── routers/           # auth, students, mentors, risk, schedule, dev, workflows, reports
│   │   ├── services/          # allocation.py, risk.py, scheduler.py, repair.py, reports.py
│   │   └── security/          # jwt, rbac dependencies, audit logger
│   ├── seed/
│   │   ├── generate_seed.py   # deterministic seed (fixed random seed)
│   │   └── ground_truth.json  # which students are truly at risk
│   ├── tests/
│   └── requirements.txt
├── verifier/
│   └── verify.py
├── frontend/
│   └── (Vite React app)
└── docker-compose.yml         # postgres (+ optional api) for one-command start
```

## 6. Data model (core tables)

- `departments(id, name)`
- `users(id, email, password_hash, role, department_id, name)`  role in STUDENT, MENTOR, HOD, ADMIN
- `students(id, user_id, roll_no, department_id, semester, cgpa, backlog_count, mentor_id)`
- `faculty(id, user_id, department_id, mentor_capacity)`  capacity default 15 to 20
- `courses(id, department_id, semester, name, credits, faculty_id)`
- `rooms(id, name, capacity, type)`
- `timeslots(id, day, period)`
- `timetable_entries(id, course_id, faculty_id, room_id, timeslot_id, student_group)`
- `disruptions(id, kind, room_id|faculty_id, timeslot_id|date, created_at, resolved)`
- `attendance(id, student_id, course_id, date, present)`
- `marks(id, student_id, course_id, exam_type, score, max_score)`  includes internals
- `mentor_meetings(id, mentor_id, student_id, date, notes, action_items_json)`
- `action_plans(id, student_id, mentor_id, text, due_date, status)`
- `risk_flags(id, student_id, kind, severity, reason, created_at, resolved)`
- `escalations(id, student_id, from_role, to_role, reason, status, created_at)`
- `skills(id, student_id, name, level)`, `certifications(id, student_id, title, issuer, date)`
- `projects(id, student_id, title, description, link)`, `hackathons(id, student_id, name, result)`
- `internships(id, student_id, company, role, from_date, to_date)`, `placement_records(id, student_id, company, status, package)`
- `clubs(id, name)`, `club_memberships(id, student_id, club_id, credits)`
- `growth_plans(id, student_id, semester, goals_json, status)`
- `requests(id, student_id, type, details, status, current_approver_role, created_at)`  type in LEAVE, MEDICAL, BONAFIDE, NOC
- `grievances(id, student_id, category, text, status, sla_due_at, assigned_role, created_at)`
- `audit_log(id, user_id, role, action, entity, entity_id, at)`  every write and sensitive read

Add indexes on foreign keys and on `timetable_entries(room_id, timeslot_id)`, `(faculty_id, timeslot_id)`.

## 7. Engine specs (deterministic)

### 7.1 Mentor allocation
- Input: students and faculty by department. Constraint: each mentor <= capacity (15 to 20).
- Method: sort students, distribute to mentors in the same department round-robin by current load, optionally weighting by risk so high-risk students spread across mentors. Never exceed capacity. If total capacity is short, return an explicit error listing unallocated students.
- Re-run must be idempotent and reproducible.

### 7.2 Risk flags (thresholds live in `config.py`)
- Attendance drop: overall attendance below 75%, or drop of more than 15 points between periods.
- Internal marks drop: internal average down more than 20% vs previous term, or below 40%.
- CGPA dip: CGPA down 0.5 or more vs previous semester.
- Backlog accumulation: 2 or more active backlogs.
- Each flag stores `kind`, `severity` (LOW, MED, HIGH) and a human-readable `reason`.
- Score combines flags; student is "at risk" if any HIGH or 2+ MED. Must match `ground_truth.json` on the seed cohort. Also expose `POST /risk/recompute` so a freshly injected cohort gets flagged live.

### 7.3 Timetable scheduler
- Hard constraints: a room hosts one class per slot; a faculty teaches one class per slot; a student group attends one class per slot; room capacity >= group size.
- Method: backtracking with most-constrained-first ordering. Soft goals (optional): spread classes across days, avoid faculty gaps.
- Output must pass the checker function `find_conflicts(timetable) == []`.

### 7.4 Disruption repair
- Input: a disruption (room unavailable or faculty unavailable at given slots).
- Method: take affected entries only, reassign room or substitute faculty/slot using the same solver with all other entries fixed. Do not break unaffected entries. Re-run `find_conflicts`; must return empty.
- Endpoint returns the diff (moved entries) and conflict count. Must finish in a few seconds.

### 7.5 Escalation workflow
- Mentor to HOD to Admin. Triggers: HIGH risk unresolved after N days, or missed meetings. Log every step in `escalations` and `audit_log`.

## 8. RBAC matrix

| Resource | Student | Faculty Mentor | HOD | Admin/T&P |
|---|---|---|---|---|
| Own profile and data | read, edit dev modules | read | read | read |
| Mentees' data | no | own mentees only | own department only | all |
| Risk flags | own (read) | own mentees | own department | all |
| Timetable | own group (read) | own classes (read) | department (read) | full (read, write, repair) |
| Mentor allocation | no | view own mentees | approve, view dept | run, override |
| Leave, bonafide, NOC | submit | approve (leave) | approve | approve (NOC, bonafide) |
| Grievances | submit and track | handle assigned | escalate, handle | handle all, SLA view |
| Placement and T&P data | own | no | dept view | full |
| Reports (CSV/PDF) | own | mentees | department | all |
| Audit log | no | no | dept scope | full |

Implementation: one FastAPI dependency `require_role(...)` plus a `scope_filter(user)` applied to every query, so scope (own, mentees, department) is enforced server side. Never trust the frontend for access.

## 9. API contract (summary, M1 expands in `docs/API_CONTRACT.md`)

Base path `/api/v1`. All responses JSON. Auth header `Authorization: Bearer <jwt>`.

- `POST /auth/login`, `GET /auth/me`
- `GET /students`, `GET /students/{id}`, `GET /students/{id}/summary`
- `POST /mentors/allocate`, `GET /mentors/{id}/mentees`, `POST /meetings`, `GET /meetings`
- `POST /action-plans`, `PATCH /action-plans/{id}`
- `GET /risk/flags`, `POST /risk/recompute`, `POST /escalations`, `PATCH /escalations/{id}`
- `GET /schedule`, `POST /schedule/generate`, `POST /schedule/disruptions`, `GET /schedule/conflicts`
- `GET/POST /dev/skills|certifications|projects|hackathons|internships|clubs|growth-plans`, `GET /dev/placement-readiness/{student_id}`
- `POST /requests`, `PATCH /requests/{id}/decision`, `POST /grievances`, `PATCH /grievances/{id}`, `GET /grievances/sla`
- `GET /reports/{name}.csv`, `GET /reports/{name}.pdf`
- `GET /audit`

## 10. Seed data

`backend/seed/generate_seed.py` must be deterministic (fixed random seed) and create: 3 to 4 departments, 8 semesters, ~300 students, ~25 to 40 faculty, courses, rooms, timeslots, 1 to 2 semesters of attendance and marks, clubs, placement records, a base timetable, **and 4 demo logins (one per role)**. It also writes `ground_truth.json` listing the truly at-risk students, used by the verifier and the live demo. Provide a second script `seed/inject_cohort.py` that adds a fresh at-risk cohort for the live test.

## 11. Verifier spec (`verifier/verify.py`)

Prints a pass/fail table and exits non-zero on failure. Checks:
1. **Timetable:** pull all entries, assert 0 room, faculty and group clashes.
2. **Mentor load:** every mentor's mentee count <= capacity, every student has a mentor.
3. **RBAC:** log in as each of 4 roles, call a fixed list of allowed and forbidden endpoints, assert 200 for allowed and 403 for forbidden, and assert data scoping (a student sees only own rows, a mentor only own mentees, HOD only own department).
4. **Risk accuracy:** compare computed flags with `ground_truth.json`, report precision and recall (target 100% on seed cohort).
5. **Disruption drill:** inject a disruption via API, assert repair returns 0 conflicts and unaffected entries unchanged.
Must run with one command: `python verifier/verify.py --base-url http://localhost:8001`.

## 12. Work split

| Area | M1 (backend) | M2 (frontend) |
|---|---|---|
| Foundation | Repo, docker-compose, DB schema, seed data, auth, RBAC, API contract | Vite app, routing, login page, role-based layout shell, API client |
| Engines | Allocation, risk engine, scheduler, repair, escalation | Mentor dashboard (mentees, meetings, action plans), risk flag views, timetable viewer with disruption button |
| Modules | Development, placement, requests, grievance and SLA endpoints | Student dashboard (portfolio, skills, club credits, growth plan, requests, grievances), HOD and Admin dashboards |
| Quality | Verifier, pytest, reports endpoints (CSV, PDF) | Report download buttons, charts, UX polish, demo flow |
| Demo | Live stage runbook and rehearsal (both) | Demo accounts and sample screens (both) |

Rule: M2 starts with mock responses that match `API_CONTRACT.md` shapes (only until M1's endpoint is live), then switches to the real API. Final demo must use the real API and DB only.

## 13. Build order (priority)

1. **Setup:** repo, folders, docker-compose with Postgres, FastAPI hello-world, Vite hello-world. (M1 + M2)
2. **Schema + seed + ground truth + 4 demo logins.** (M1)
3. **Auth + RBAC + audit log, and `API_CONTRACT.md` published.** (M1) Frontend shell and login in parallel. (M2)
4. **Verifier skeleton** that already checks RBAC and mentor load. (M1)
5. **Mentor allocation + risk engine**, then meetings, action plans, escalations. (M1) Mentor and student dashboards. (M2)
6. **Scheduler + conflict checker + disruption repair.** (M1) Timetable view and disruption trigger UI. (M2)
7. **Development modules, requests, grievances with SLA.** (M1 API, M2 UI)
8. **Reports (CSV, PDF), charts, HOD and Admin dashboards.** (both)
9. **Full verifier run, bug fixes, live-stage rehearsal** (inject disruption + inject cohort, repeat until clean). (both)
10. **README, final PROGRESS.md entry, final push.** (both)

Cut order if time runs short: club credits UI, PDF reports, soft scheduling goals, GraphQL. Never cut: DB-backed API, RBAC, scheduler with 0 conflicts, repair, risk flags, verifier.

## 14. Working agreements

- Commit small and often with clear messages. Push at least every hour so judges see steady progress.
- Branches: `m1/<topic>`, `m2/<topic>`. Merge to `main` through PRs. `main` must always run.
- Update `docs/PROGRESS.md` after every milestone and `docs/TASKS.md` when status changes.
- Never commit secrets. Use `.env` (ignored) and commit `.env.example`.
- Code style: Python formatted with black, type hints on services. Frontend: functional components, one API client file.
- One-command start documented in README: `docker compose up` then seed script.

## 15. Handoff prompt (paste into any LLM to continue)

> I am M1 on team CTRL_FREAKS at YCCE HACKumbh 2026, problem ED-04 (student development and
> mentor-mentee ERP). Read `docs/PROJECT_PLAN.md` fully. Stack is locked: PostgreSQL, FastAPI
> (Python), React/Vite. Rules: deterministic engines only, 0 hard-constraint violations,
> RBAC across Student/Faculty Mentor/HOD/Admin, mandatory verifier script. Current step in
> the build order: **<fill in step number>**. Generate complete, runnable code for that step
> only, following the repo layout and data model in the plan, and tell me which files to
> create and how to test them.
