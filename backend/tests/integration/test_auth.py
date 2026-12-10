"""Auth endpoints against the real (rolled-back) test database."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import create_token
from app.db.models import RefreshToken, User

AUTH = "/api/v1/auth"
EMAIL = "ana@example.com"
PASSWORD = "correct-horse-battery"  # noqa: S105  # test fixture value


@pytest.fixture(autouse=True)
def _relaxed_rate_limit(app: FastAPI) -> None:
    """These tests make many auth calls; the limit itself is tested in test_auth_rate_limit."""
    app.dependency_overrides[get_settings] = lambda: Settings(auth_rate_limit_per_minute=1000)


def register(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> Response:
    body = {"email": email, "password": password, "display_name": "Ana"}
    response: Response = client.post(f"{AUTH}/register", json=body)
    return response


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> Response:
    response: Response = client.post(
        f"{AUTH}/login", data={"username": email, "password": password}
    )
    return response


def tokens(client: TestClient) -> dict[str, str]:
    """Register (if needed) and log in; return the token pair."""
    register(client)
    response = login(client)
    assert response.status_code == 200
    body: dict[str, str] = response.json()
    return body


def refresh(client: TestClient, token: str) -> Response:
    response: Response = client.post(f"{AUTH}/refresh", json={"refresh_token": token})
    return response


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def assert_unauthorized(response: Response) -> None:
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["www-authenticate"] == "Bearer"


# --- register ---------------------------------------------------------------------------


def test_register_creates_user_without_hash(db_client: TestClient, session: Session) -> None:
    response = register(db_client, email="  Ana@Example.COM ")

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert body["display_name"] == "Ana"
    assert body["role"] == "viewer"
    assert set(body) == {"id", "email", "display_name", "role", "preferred_genres", "created_at"}
    stored = session.scalar(select(User).where(User.email == EMAIL))
    assert stored is not None
    assert stored.password_hash.startswith("$argon2id$")


def test_register_duplicate_email_conflicts(db_client: TestClient) -> None:
    register(db_client)

    response = register(db_client, email=EMAIL.upper())

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


@pytest.mark.parametrize(
    "body",
    [
        {"email": "not-an-email", "password": PASSWORD, "display_name": "Ana"},
        {"email": EMAIL, "password": "short", "display_name": "Ana"},
        {"email": EMAIL, "password": "x" * 129, "display_name": "Ana"},
        {"email": EMAIL, "password": PASSWORD, "display_name": "   "},
        {"email": EMAIL, "password": PASSWORD},
    ],
)
def test_register_validation_errors(db_client: TestClient, body: dict[str, str]) -> None:
    response = db_client.post(f"{AUTH}/register", json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


# --- login ------------------------------------------------------------------------------


def test_login_returns_token_pair(db_client: TestClient) -> None:
    register(db_client)

    response = login(db_client, email=" ANA@example.com ")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"access_token", "refresh_token", "token_type"}
    assert body["token_type"] == "bearer"  # noqa: S105  # token kind, not a secret


@pytest.mark.parametrize(
    ("email", "password"), [(EMAIL, "wrong-password"), ("nobody@example.com", PASSWORD)]
)
def test_login_bad_credentials_generic_401(
    db_client: TestClient, email: str, password: str
) -> None:
    register(db_client)

    response = login(db_client, email=email, password=password)

    assert_unauthorized(response)
    assert response.json()["error"]["message"] == "Incorrect email or password."


def test_login_inactive_user_401(db_client: TestClient, session: Session) -> None:
    register(db_client)
    user = session.scalars(select(User).where(User.email == EMAIL)).one()
    user.is_active = False
    session.flush()

    response = login(db_client)

    assert_unauthorized(response)
    assert response.json()["error"]["message"] == "Incorrect email or password."


def test_login_missing_fields_422(db_client: TestClient) -> None:
    response = db_client.post(f"{AUTH}/login", data={"username": EMAIL})

    assert response.status_code == 422


# --- refresh ----------------------------------------------------------------------------


def test_refresh_rotates_and_old_token_stops_working(db_client: TestClient) -> None:
    old = tokens(db_client)

    response = refresh(db_client, old["refresh_token"])

    assert response.status_code == 200
    new = response.json()
    assert new["refresh_token"] != old["refresh_token"]
    assert db_client.get("/api/v1/users/me", headers=bearer(new["access_token"])).status_code == 200
    assert_unauthorized(refresh(db_client, old["refresh_token"]))


def test_refresh_reuse_revokes_all_active_tokens(db_client: TestClient, session: Session) -> None:
    first = tokens(db_client)
    other_device = login(db_client).json()
    rotated = refresh(db_client, first["refresh_token"]).json()

    assert_unauthorized(refresh(db_client, first["refresh_token"]))  # reuse detected

    assert_unauthorized(refresh(db_client, rotated["refresh_token"]))
    assert_unauthorized(refresh(db_client, other_device["refresh_token"]))
    active = session.scalars(select(RefreshToken).where(RefreshToken.revoked_at.is_(None)))
    assert list(active) == []


@pytest.mark.parametrize("token", ["garbage", "a.b.c"])
def test_refresh_invalid_token_401(db_client: TestClient, token: str) -> None:
    assert_unauthorized(refresh(db_client, token))


def test_refresh_with_access_token_401(db_client: TestClient) -> None:
    pair = tokens(db_client)

    assert_unauthorized(refresh(db_client, pair["access_token"]))


def test_refresh_unknown_but_validly_signed_token_401(db_client: TestClient) -> None:
    token = create_token(1, "refresh", get_settings()).token  # never stored

    assert_unauthorized(refresh(db_client, token))


@pytest.mark.parametrize("body", [{}, {"refresh_token": ""}])
def test_refresh_validation_422(db_client: TestClient, body: dict[str, str]) -> None:
    assert db_client.post(f"{AUTH}/refresh", json=body).status_code == 422


# --- logout -----------------------------------------------------------------------------


def test_logout_revokes_refresh_token(db_client: TestClient) -> None:
    pair = tokens(db_client)

    response = db_client.post(f"{AUTH}/logout", json={"refresh_token": pair["refresh_token"]})

    assert response.status_code == 204
    assert response.content == b""
    assert_unauthorized(refresh(db_client, pair["refresh_token"]))


def test_logout_twice_is_idempotent(db_client: TestClient) -> None:
    pair = tokens(db_client)
    body = {"refresh_token": pair["refresh_token"]}

    assert db_client.post(f"{AUTH}/logout", json=body).status_code == 204
    assert db_client.post(f"{AUTH}/logout", json=body).status_code == 204


def test_logout_invalid_token_401(db_client: TestClient) -> None:
    assert_unauthorized(db_client.post(f"{AUTH}/logout", json={"refresh_token": "garbage"}))


def test_logout_validation_422(db_client: TestClient) -> None:
    assert db_client.post(f"{AUTH}/logout", json={}).status_code == 422


def test_auth_routes_listed_in_openapi(db_client: TestClient) -> None:
    paths = db_client.get("/openapi.json").json()["paths"]

    for route in ("register", "login", "refresh", "logout"):
        assert f"{AUTH}/{route}" in paths
