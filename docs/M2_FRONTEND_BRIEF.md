# M2 Frontend Brief (CTRL_FREAKS, ED-04)

Read `docs/PROJECT_PLAN.md` first. This file is your working brief. You own everything in `frontend/`.
M1 builds the backend (FastAPI + PostgreSQL). You build the React app that talks to it.

## 1. Stack (locked)

React + Vite, Tailwind CSS, React Router, Axios, Recharts. Plain JavaScript or TypeScript, your choice (TypeScript preferred).

## 2. Setup (do this first)

1. Install Node LTS from nodejs.org (check with `node -v`).
2. Clone the team repo and create a branch: `git checkout -b m2/frontend-shell`
3. From the repo root:
   ```
   npm create vite@latest frontend -- --template react-ts
   cd frontend
   npm install
   npm install axios react-router-dom recharts
   npm install -D tailwindcss @tailwindcss/vite
   npm run dev
   ```
4. Follow the Tailwind + Vite setup guide on tailwindcss.com (the Vite plugin method).
5. Add `frontend/.env.example` containing `VITE_API_BASE_URL=http://localhost:8000/api/v1`. Never commit `.env`.

## 3. Suggested structure

```
frontend/src/
├── api/
│   ├── client.ts        # ONE axios instance: base URL, attaches JWT, handles 401
│   ├── auth.ts, students.ts, risk.ts, schedule.ts, mentors.ts, ...
│   └── mocks.ts         # temporary mock data, remove when backend is live
├── auth/                # AuthContext, useAuth, ProtectedRoute, RoleRoute
├── components/          # Layout, Sidebar, Navbar, DataTable, Card, Badge, Spinner, ErrorBox, EmptyState
├── pages/
│   ├── Login.tsx
│   ├── student/Dashboard.tsx
│   ├── mentor/Dashboard.tsx
│   ├── hod/Dashboard.tsx
│   └── admin/Dashboard.tsx
├── App.tsx              # routes
└── main.tsx
```

## 4. First checkpoint (build only this, then stop for review)

1. **Login page.** Email and password, calls `POST /auth/login`, stores the token, redirects by role.
2. **Role-aware shell.** Sidebar and navbar that show different links per role (STUDENT, MENTOR, HOD, ADMIN). Logout button.
3. **One simple dashboard per role** (see section 6).
4. **API client** with loading, empty, success and error states, plus clean handling of expired or invalid sessions (401 means clear token and go to login).

Do not polish charts, reports or optional modules until M1 and the team review this checkpoint.

## 5. Rules

- The backend is the only authority for access. Route guards in React are for UX only.
- Never show data the role should not see. If an API returns 403, show a clear "not allowed" message.
- No localStorage as a database. Keeping the JWT in memory or `localStorage` is acceptable for the hackathon, but add a code comment noting the security trade-off (XSS risk). Never store student records client-side.
- All API calls go through `api/client.ts`. No `fetch` or axios calls scattered in components.
- Final demo uses the real API and database only. Mocks are temporary.
- Every page needs loading, empty and error states.
- Use roles exactly as the backend sends them: `STUDENT`, `MENTOR`, `HOD`, `ADMIN`.

## 6. Screens

| Role | Dashboard first version |
|---|---|
| Student | Own profile card, risk summary (flags with severity badges), own timetable grid, development summary (skills, certifications, club credits count) |
| Mentor | Table of assigned mentees with risk badge, open flags list, links to meetings and action plans |
| HOD | Department overview (student count, at-risk count, mentor load), pending approvals list |
| Admin | System overview cards, buttons for Allocate Mentors, Generate Timetable, Report Disruption, link to audit log, Judge Mode entry (disabled until backend ready) |

Later (after review): meetings and action plans forms, escalations, timetable viewer with disruption button, development modules (skills, portfolio, placement, growth plans), leave/bonafide/NOC requests, grievances with SLA, CSV/PDF download buttons, charts (Recharts), Judge Mode screen with before/after timetable diff.

## 7. Provisional API shapes (mock against these)

The official contract is published in `docs/API_CONTRACT.md` after backend Milestone 3. Until then use these shapes, and **keep all shape-dependent code inside `src/api/` so a change is a one-file fix.** Base path `/api/v1`, header `Authorization: Bearer <jwt>`.

```jsonc
// POST /auth/login   body: { "email": "...", "password": "..." }
{ "access_token": "jwt...", "token_type": "bearer",
  "user": { "id": 1, "name": "Asha Rao", "email": "...", "role": "STUDENT", "department_id": 2 } }

// GET /auth/me
{ "id": 1, "name": "Asha Rao", "email": "...", "role": "MENTOR", "department_id": 2 }

// GET /students   (scoped by role on the server)
[ { "id": 10, "roll_no": "CS21001", "name": "...", "department_id": 2, "semester": 5,
    "cgpa": 7.4, "backlog_count": 1, "mentor_id": 4, "at_risk": true } ]

// GET /risk/flags
[ { "id": 55, "student_id": 10, "kind": "ATTENDANCE", "severity": "HIGH",
    "reason": "Attendance 62% is below 75%", "created_at": "2026-12-18T10:00:00Z", "resolved": false } ]

// GET /schedule
[ { "id": 301, "course": "Data Structures", "faculty": "Dr. Rao", "room": "A-204",
    "day": "MON", "period": 2, "student_group": "CSE-S5-A" } ]

// GET /schedule/conflicts
{ "conflict_count": 0, "conflicts": [] }

// POST /schedule/disruptions   body: { "kind": "ROOM", "room_id": 7, "timeslot_ids": [12, 13] }
{ "conflict_count": 0, "moved": [ { "entry_id": 301, "from": {...}, "to": {...} } ], "unresolved": [] }

// Error shape (all endpoints)
{ "detail": "human readable message" }   // with HTTP 401, 403, 404, 409 or 422
```

Status codes: `401` not logged in or token invalid, `403` logged in but not allowed.

## 8. Demo logins

Backend will seed four local-dev accounts (one per role) and document the credentials in the README after Milestone 2. Until then, mock the login to return each role.

## 9. Git workflow

- Branch: `m2/<topic>`. Commit small and often. Push at least hourly so judges see progress.
- Open a PR into `main` for review. `main` must always run.
- Update `docs/PROGRESS.md` after each milestone.
- Do not edit `backend/` files. Ask M1 for any API change and write it down in the PR.

## 10. Questions to raise with M1

If a field you need is missing from a response, or a screen needs a new endpoint, write it in `docs/API_REQUESTS.md` (one bullet each: endpoint, role, fields needed) and tell M1.

## 11. Handoff prompt for an LLM (paste into any assistant)

> I am M2 on team CTRL_FREAKS at YCCE HACKumbh 2026, problem ED-04 (mentor-mentee ERP).
> I build the React + Vite + Tailwind frontend that calls a FastAPI backend. Read
> `docs/PROJECT_PLAN.md` and `docs/M2_FRONTEND_BRIEF.md`. Rules: all API calls go through
> one axios client, backend is the only access authority, every page has loading, empty
> and error states, roles are STUDENT/MENTOR/HOD/ADMIN. Current task: **<fill in>**.
> Give complete runnable code and tell me which files to create and how to test.
