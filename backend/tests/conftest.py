"""Shared test fixtures."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.rate_limit import auth_rate_limiter
from app.main import create_app

pytest_plugins = ["tests.db_fixtures"]


@pytest.fixture(autouse=True)
def _reset_auth_rate_limiter() -> Iterator[None]:
    """Every test starts with an empty rate-limit window."""
    auth_rate_limiter.reset()
    yield
    auth_rate_limiter.reset()


@pytest.fixture
def app() -> FastAPI:
    """A fresh app with test settings."""
    return create_app(Settings(app_env="test"))


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """HTTP client bound to the test app; unhandled errors become 500 responses."""
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
