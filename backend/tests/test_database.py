import pytest
from pydantic import ValidationError
from sqlalchemy import inspect, text


def test_database_connectivity():
    from app.db import get_engine

    with get_engine().connect() as conn:
        assert conn.execute(text("SELECT 1")).scalar() == 1


def test_migrations_created_departments_table():
    from app.db import get_engine

    insp = inspect(get_engine())
    assert "departments" in insp.get_table_names()
    cols = {c["name"] for c in insp.get_columns("departments")}
    assert {"id", "name", "created_at"} <= cols
    uniques = [u["column_names"] for u in insp.get_unique_constraints("departments")]
    assert ["name"] in uniques


def test_alembic_is_at_head(migrated_test_database):
    from alembic.script import ScriptDirectory
    from alembic.runtime.migration import MigrationContext
    from app.db import get_engine

    head = ScriptDirectory.from_config(migrated_test_database).get_current_head()
    with get_engine().connect() as conn:
        assert MigrationContext.configure(conn).get_current_revision() == head


def test_settings_reject_missing_or_weak_secrets(monkeypatch):
    from app.config import Settings

    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://u:p@localhost/db", jwt_secret="short")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret="x" * 40)  # database_url missing


def test_settings_normalise_and_validate_database_url():
    from app.config import Settings

    s = Settings(_env_file=None, database_url="postgresql://u:p@localhost/db", jwt_secret="x" * 40)
    assert s.database_url.startswith("postgresql+psycopg://")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="mysql://u:p@localhost/db", jwt_secret="x" * 40)
