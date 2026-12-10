"""Fixtures for tests that need PostgreSQL: an isolated `<db>_test` database at head.

The test database name derives from DATABASE_URL, so parallel runs with different
DATABASE_URL database names never share data.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.config import get_settings


def _test_url() -> str:
    url = make_url(get_settings().database_url)
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


def _ensure_database(url: str) -> None:
    """Create the test database if it does not exist (CREATE DATABASE needs autocommit)."""
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": target.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    """Alembic config pointed at the test database."""
    url = _test_url()
    _ensure_database(url)
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def engine(alembic_config: Config) -> Iterator[Engine]:
    """Engine on a test database rebuilt from scratch with all migrations."""
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    test_engine = create_engine(_test_url())
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session whose changes are rolled back after each test."""
    with engine.connect() as conn:
        outer = conn.begin()
        db = Session(bind=conn, join_transaction_mode="create_savepoint")
        yield db
        db.close()
        outer.rollback()


@pytest.fixture
def db_client(app: FastAPI, session: Session) -> Iterator[TestClient]:
    """HTTP client whose requests use the rolled-back test `session`."""
    app.dependency_overrides[get_db] = lambda: session
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()
