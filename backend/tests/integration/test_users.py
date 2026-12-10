"""GET /users/me and the admin_only dependency."""

from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import admin_only
from app.db.models import User

ME = "/api/v1/users/me"
EMAIL = "ana@example.com"
PASSWORD = "correct-horse-battery"  # noqa: S105  # test fixture value


def _sign_up(client: TestClient) -> dict[str, str]:
    body = {"email": EMAIL, "password": PASSWORD, "display_name": "Ana"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    response = client.post("/api/v1/auth/login", data={"username": EMAIL, "password": PASSWORD})
    pair: dict[str, str] = response.json()
    return pair


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _stored_user(session: Session) -> User:
    return session.scalars(select(User).where(User.email == EMAIL)).one()


def _assert_unauthorized(response: Response) -> None:
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_returns_current_user(db_client: TestClient) -> None:
    pair = _sign_up(db_client)

    response = db_client.get(ME, headers=_bearer(pair["access_token"]))

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == EMAIL
    assert "password_hash" not in body


def test_me_without_token_401(db_client: TestClient) -> None:
    _assert_unauthorized(db_client.get(ME))


def test_me_with_bad_token_401(db_client: TestClient) -> None:
    _assert_unauthorized(db_client.get(ME, headers=_bearer("not-a-token")))


def test_me_with_refresh_token_401(db_client: TestClient) -> None:
    pair = _sign_up(db_client)

    _assert_unauthorized(db_client.get(ME, headers=_bearer(pair["refresh_token"])))


def test_me_for_deactivated_user_401(db_client: TestClient, session: Session) -> None:
    pair = _sign_up(db_client)
    _stored_user(session).is_active = False
    session.flush()

    _assert_unauthorized(db_client.get(ME, headers=_bearer(pair["access_token"])))


@pytest.fixture
def admin_route(app: FastAPI) -> str:
    """A throwaway route guarded by admin_only (exists only in these tests)."""

    @app.get("/test-admin")
    def admin_area(user: Annotated[User, Depends(admin_only)]) -> dict[str, str]:
        return {"email": user.email}

    return "/test-admin"


def test_admin_only_forbids_viewer(db_client: TestClient, admin_route: str) -> None:
    pair = _sign_up(db_client)

    response = db_client.get(admin_route, headers=_bearer(pair["access_token"]))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_admin_only_allows_admin(db_client: TestClient, session: Session, admin_route: str) -> None:
    pair = _sign_up(db_client)
    _stored_user(session).role = "admin"
    session.flush()

    response = db_client.get(admin_route, headers=_bearer(pair["access_token"]))

    assert response.status_code == 200
    assert response.json() == {"email": EMAIL}


def test_admin_only_requires_authentication(db_client: TestClient, admin_route: str) -> None:
    _assert_unauthorized(db_client.get(admin_route))
