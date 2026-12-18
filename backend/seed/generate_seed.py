"""Deterministic demo seed.

Run from backend/ (after `alembic upgrade head`):

    python -m seed.generate_seed

STRATEGY: clear and recreate. All application tables are emptied (TRUNCATE ... RESTART IDENTITY)
and rebuilt inside ONE transaction, so running it twice gives identical data and never duplicates
anything; if anything fails, nothing is changed. Because it wipes data, it refuses to run when
APP_ENV=production. Every seeded user shares one local-development password (see README).
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import insert, text
from sqlalchemy.engine import Connection, Engine

from app.config import get_settings
from app.db import get_engine
from app.models import Base
from app.security.passwords import hash_password
from seed.dataset import DEMO_EMAILS, INSERT_ORDER, build_dataset, ground_truth_text

GROUND_TRUTH_PATH = Path(__file__).with_name("ground_truth.json")
DEMO_PASSWORD_ENV = "SEED_DEMO_PASSWORD"
DEFAULT_DEMO_PASSWORD = "Demo@12345"  # local development only


def demo_password() -> str:
    return os.environ.get(DEMO_PASSWORD_ENV, DEFAULT_DEMO_PASSWORD)


def truncate_all(conn: Connection) -> None:
    names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    conn.execute(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))


def reset_sequences(conn: Connection) -> None:
    """Rows were inserted with explicit ids in some tables; move each id sequence past the maximum."""
    for table in Base.metadata.sorted_tables:
        if "id" in table.c and table.c.id.primary_key:
            q = f'"{table.name}"'
            conn.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{q}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {q}), 1), (SELECT COUNT(*) > 0 FROM {q}))"
            ))


def run(engine: Engine, ground_truth_path: Path | None = GROUND_TRUTH_PATH) -> dict[str, int]:
    """Rebuild the demo data. Returns {table: row count}. Writes ground truth if a path is given."""
    dataset = build_dataset()
    password_hash = hash_password(demo_password())  # hashed once; bcrypt is slow on purpose
    for row in dataset.tables["users"]:
        row["password_hash"] = password_hash

    with engine.begin() as conn:
        truncate_all(conn)
        for name in INSERT_ORDER:
            rows = dataset.tables[name]
            if rows:
                conn.execute(insert(Base.metadata.tables[name]), rows)
        reset_sequences(conn)

    if ground_truth_path is not None:
        ground_truth_path.write_text(ground_truth_text(dataset.ground_truth), encoding="utf-8")
    return {name: len(dataset.tables[name]) for name in INSERT_ORDER}


def main() -> int:
    parser = argparse.ArgumentParser(description="Clear and recreate the deterministic demo data.")
    parser.add_argument("--no-ground-truth", action="store_true", help="do not rewrite ground_truth.json")
    args = parser.parse_args()

    if get_settings().app_env.lower() == "production":
        print("Refusing to run: APP_ENV=production (this command deletes all data).", file=sys.stderr)
        return 2

    counts = run(get_engine(), None if args.no_ground_truth else GROUND_TRUTH_PATH)
    print("Seed complete (cleared and recreated):")
    for name, n in counts.items():
        print(f"  {name:<18}{n:>7}")
    print("\nDemo logins (local development only):")
    for role in ("student", "mentor", "hod", "admin"):
        print(f"  {role:<8}{DEMO_EMAILS[role]}   password: {demo_password()}")
    if not args.no_ground_truth:
        print(f"\nGround truth written to {GROUND_TRUTH_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
