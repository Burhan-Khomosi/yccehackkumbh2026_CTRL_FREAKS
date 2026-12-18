# API Contract — YCCE ED-04 ERP

Base URL: `http://localhost:8000/api/v1` (Health check at `GET /health`).
Auth header: `Authorization: Bearer <access_token>`.
All errors follow `{ "detail": "<message>", "request_id": "<id>" }`.
Roles: `STUDENT`, `MENTOR`, `HOD`, `ADMIN`.

## 1. System & Auth

- `GET /health` -> `200 { status: "ok", database: "up", version, environment }` (`503` if DB is down)
- `POST /auth/login` -> body `{ email, password }` -> `{ access_token, token_type: "bearer", user: { id, name, email, role, department_id, department_name, student_id, faculty_id } }`
- `GET /auth/me` -> `{ id, name, email, role, department_id, department_name, student_id, faculty_id }`

## 2. Students & Mentoring

- `GET /students` *(scoped)* -> list of `{ id, roll_no, name, email, department_id, department_name, semester, section, cgpa, prev_cgpa, backlog_count, mentor_id, mentor_name, at_risk, risk_level }`
- `GET /students/{id}` *(scoped)* -> full student record
- `GET /students/{id}/summary` *(scoped)* -> `{ student_id, at_risk, risk_level, attendance_pct, risk_flags, skills_count, certifications_count, projects_count, hackathons_count, internships_count, club_credits }`
- `POST /mentors/allocate` *(ADMIN)* -> `{ allocated, unallocated, assignments }`
- `GET /mentors/{id}/mentees` *(MENTOR own / HOD dept / ADMIN)* -> list of mentees
- `GET /mentors/loads` *(HOD dept / ADMIN)* -> list of `{ mentor_id, name, department_id, capacity, load }`
- `GET /meetings` *(scoped)*, `POST /meetings` *(MENTOR/ADMIN)* `{ student_id, date, notes?, action_items }`
- `GET /action-plans` *(scoped)*, `POST /action-plans` *(MENTOR/ADMIN)* `{ student_id, text, due_date? }`, `PATCH /action-plans/{id}` `{ status }`
- `GET /escalations` *(MENTOR/HOD/ADMIN)*, `POST /escalations` *(MENTOR/HOD)* `{ student_id, reason }`, `PATCH /escalations/{id}` *(HOD/ADMIN)* `{ status?, escalate_to_admin? }`

## 3. Early-Warning Risk Engine

- `GET /risk/flags` *(scoped)* -> list of `{ id, student_id, roll_no, student_name, department_id, kind, severity, reason, created_at, resolved }`
- `GET /risk/summary` *(scoped)* -> `{ total_students, at_risk_students, active_flags, by_severity, by_kind }`
- `POST /risk/recompute` *(ADMIN)* -> `{ students_scanned, at_risk_students, active_flags, message }`

## 4. Timetable & Disruption Repair

- `GET /schedule` *(scoped: STUDENT own group, MENTOR own classes, HOD dept, ADMIN all)* -> list of `{ id, course_id, course_code, course, department_id, faculty_id, faculty, room_id, room, room_capacity, timeslot_id, day, period, student_group, group_size }`
- `GET /schedule/meta` -> `{ rooms, timeslots, faculty }`
- `GET /schedule/conflicts` *(HOD/ADMIN)* -> `{ conflict_count, conflicts }`
- `GET /schedule/disruptions` *(HOD/ADMIN)* -> disruption history
- `POST /schedule/generate` *(ADMIN)* -> `{ scheduled, conflict_count: 0 }`
- `POST /schedule/disruptions` *(ADMIN)* body `{ kind: "ROOM" | "FACULTY", room_id?, faculty_id?, timeslot_ids: number[], note? }` -> `{ disruption_id, moved, unresolved, conflict_count: 0 }`

## 5. Holistic Development & T&P

- `GET /dev/skills`, `POST /dev/skills` `{ name, level }`
- `GET /dev/certifications`, `POST /dev/certifications` `{ title, issuer, issued_on? }`
- `GET /dev/projects`, `POST /dev/projects` `{ title, description?, link? }`
- `GET /dev/hackathons`, `POST /dev/hackathons` `{ name, result? }`
- `GET /dev/internships`, `POST /dev/internships` `{ company, role, from_date, to_date }`
- `GET /dev/clubs/catalog`, `GET /dev/clubs`, `POST /dev/clubs` `{ club_id, credits }`
- `GET /dev/growth-plans`, `POST /dev/growth-plans` `{ semester, goals_json, status }`
- `GET /dev/placements` *(STUDENT own, MENTOR 403, HOD dept, ADMIN all)*, `POST /dev/placements` *(ADMIN)*
- `GET /dev/placement-readiness/{student_id}` *(scoped)* -> `{ student_id, score, label, components, suggestions }`

## 6. Campus Workflows, Reports, Audit & Judge Mode

- `GET /requests` *(scoped)*, `POST /requests` *(STUDENT)* `{ type, details? }`, `PATCH /requests/{id}/decision` *(MENTOR/HOD/ADMIN)* `{ status: "APPROVED" | "REJECTED" }`
- `GET /grievances` *(scoped)*, `POST /grievances` *(STUDENT)* `{ category, text }`, `PATCH /grievances/{id}` *(MENTOR/HOD/ADMIN)* `{ status }`
- `GET /grievances/sla` *(HOD/ADMIN)* -> `{ open, overdue, items }`
- `GET /reports/{students|risk}.{csv|pdf}` *(scoped)*
- `GET /audit` *(HOD dept / ADMIN all)*
- `GET /judge/overview` *(ADMIN)*
- `POST /judge/inject-cohort` *(ADMIN)* `{ count, tag }`
- `GET /judge/evaluate-ground-truth?cohort=seed|injected` *(ADMIN)*
