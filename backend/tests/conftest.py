"""Test setup. Tests ALWAYS run against a dedicated database whose name ends in "_test",
never the development database. It is created automatically and migrated with Alembic.
"""
import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_ENV = BACKEND_DIR.parent / ".env"


def _resolve_test_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        url = make_url(explicit)
    else:
        base = os.environ.get("DATABASE_URL") or dotenv_values(ROOT_ENV).get("DATABASE_URL")
        if not base:
            pytest.exit("Set DATABASE_URL (or TEST_DATABASE_URL) in the root .env before running tests.", 2)
        url = make_url(base)
        url = url.set(database=f"{url.database}_test")
    url = url.set(drivername="postgresql+psycopg")
    if not url.database.endswith("_test"):
        pytest.exit(f"Refusing to run tests against '{url.database}': name must end with _test.", 2)
    return url.render_as_string(hide_password=False)


TEST_DB_URL = _resolve_test_url()
# Must happen before the app is imported anywhere.
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ.setdefault("JWT_SECRET", "test-secret-" + "x" * 40)


def _create_test_database() -> None:
    url = make_url(TEST_DB_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def migrated_test_database():
    from alembic import command
    from alembic.config import Config

    _create_test_database()
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB_URL.replace("%", "%%"))
    command.upgrade(cfg, "head")
    yield cfg


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c
