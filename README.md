# YCCE HACKumbh 2026 - ED-04 Student Development and Mentor-Mentee ERP

Team **CTRL_FREAKS**. Public repository so judges can follow our progress live.
Problem: ED-04, a campus ERP with mentor-mentee allocation, early-warning risk flags,
conflict-free scheduling with live disruption repair, and strict role-based access.

| Member | Role |
|--------|------|
| M1 (Burhan) |Frontend, Backend, engines, verifier, tests |
| M2 (Sanvi) | Frontend |

Read [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) for the full plan and
[docs/PROGRESS.md](docs/PROGRESS.md) for the running log.

## Quick start (backend)

Requires **Python 3.11+** and **Docker Desktop** (running).

```bash
# 1. Configure (once)
cp .env.example .env
#    then open .env and set a real JWT_SECRET (min 32 chars):
#    python3 -c "import secrets; print(secrets.token_urlsafe(48))"

# 2. Start PostgreSQL
docker compose up -d
docker compose ps            # wait until the db shows "healthy"

# 3. Python environment (once)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 4. Create the schema from migrations
alembic upgrade head

# 5. Run the API
uvicorn app.main:app --reload --port 8001
```

Check it: open <http://localhost:8001/health>. You should see `"status": "ok"` and
`"database": "up"`. Interactive API docs: <http://localhost:8001/docs>.
If PostgreSQL is stopped (`docker compose stop`), `/health` returns HTTP 503 and `"database": "down"`.

## Quick start (frontend)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open <http://localhost:5173>. Sign in with any of the 4 demo accounts (`student@demo.local`, `mentor@demo.local`, `hod@demo.local`, `admin@demo.local`; password `Demo@12345`).

## Run the verifier

While the backend is running on port `8001`:

```bash
python3 verifier/verify.py --base-url http://localhost:8001
```

## Run the tests

```bash
cd backend && source .venv/bin/activate
pytest
```

Tests use a separate database named `<your db>_test` (created and migrated automatically).
They never touch your development data.

## Useful commands

| Task | Command |
|------|---------|
| Stop the database | `docker compose stop` |
| Wipe the database completely | `docker compose down -v` then `docker compose up -d` and `alembic upgrade head` |
| New migration after model changes | `alembic revision --autogenerate -m "describe change"` |

## Repository layout

```
backend/    FastAPI app, models, migrations, tests, seed scripts
frontend/   React + Vite app (M2)
verifier/   Standalone verification script
docs/       Plan, progress log, task board, API contract
```

## Status

Milestone 1 (runnable foundation) delivered. See `docs/PROGRESS.md`.
Seed data, demo accounts, authentication and the engines arrive in later milestones.

## License

MIT


## Fast judge showcase prototype

A self-contained working demonstration is available in [`showcase_prototype/`](showcase_prototype/). It provides a local role-based dashboard, mentor allocation, rule-based risk recomputation, timetable generation, room-outage repair, and audit activity using synthetic data. For the fastest local launch, see [`showcase_prototype/README.md`](showcase_prototype/README.md) or run `showcase_prototype/run.sh`. This prototype uses SQLite for zero-friction demonstration and is explicitly separate from the PostgreSQL production architecture required by the project plan.
