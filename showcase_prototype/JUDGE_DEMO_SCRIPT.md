# Judge demonstration — 4 to 6 minutes

## Before judges arrive

- Start the prototype and open `http://127.0.0.1:8001`.
- Confirm `/health` returns `{"status":"ok","database":"sqlite-demo","prototype":true}`.
- Use only the provided synthetic demo accounts.
- Keep API docs open in another tab at `/docs` if judges want to inspect endpoints.

## Live walkthrough

### 1. Role-aware access (45 seconds)

- Sign in as `student@ycce.edu` / `Demo@12345`.
- Point out the individual profile, own risk flags, and scoped records.
- Sign out; sign in as `mentor@ycce.edu` / `Demo@12345` and show assigned mentees.
- Sign out; sign in as `hod@ycce.edu` / `Demo@12345` and show department-level records.
- Sign in as `admin@ycce.edu` / `Demo@12345` for system controls.

### 2. Mentor allocation (30 seconds)

- Click **Allocate mentors**.
- Explain that students are sorted deterministically and allocated only to mentors in their department, choosing the least-loaded eligible mentor.
- Point out `capacity_violations: 0` in the API response.

### 3. Early-warning risk detection (45 seconds)

- Click **Recompute risk flags**.
- Explain the rule-based triggers: attendance below 75%, attendance decline greater than 15 percentage points, internal marks decline greater than 20% or below 40%, CGPA drop of at least 0.5, and at least two backlogs.
- Explain that HIGH or two MED flags makes the student at risk.
- Select a row and read its human-readable reason.

### 4. Timetable generation and disruption recovery (90 seconds)

- Click **Generate timetable**.
- Show the weekly timetable and zero-conflict result.
- Click **Simulate room outage**.
- Show the class movement diff and verify the final timetable still has zero room/faculty/group conflicts and valid room capacity.

### 5. Audit and verification (30 seconds)

- Point out that allocation, risk recomputation, timetable generation, and repair are written to the audit log.
- Click **Run integrity check** and show the independent browser-side timetable check.

## Accurate claims to make

This is a working local showcase prototype with a SQLite demo store and synthetic records. It demonstrates the key deterministic workflows and role-scoped API paths. The original project plan's PostgreSQL-backed deployment, full standalone verifier, and remaining student-development/workflow/report modules are not represented as complete by this prototype. Do not describe this prototype as production-ready or claim 100% ground-truth accuracy unless separately measured against the original seed ground truth.
