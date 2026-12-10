"""The /auth/* rate limits (per client IP, per minute).

Credential routes (login, register) allow `auth_rate_limit_per_minute` (5) requests; session
routes (refresh, logout) have their own, larger `auth_session_rate_limit_per_minute` (30)
budget so page reloads, which restore the session via /auth/refresh, never lock out login.
"""

from fastapi.testclient import TestClient

from app.core.config import get_settings

GARBAGE = {"refresh_token": "garbage"}


def test_sixth_auth_request_in_a_minute_is_rate_limited(db_client: TestClient) -> None:
    assert get_settings().auth_rate_limit_per_minute == 5
    form = {"username": "ana@example.com", "password": "wrong-password"}

    statuses = [db_client.post("/api/v1/auth/login", data=form).status_code for _ in range(5)]
    response = db_client.post("/api/v1/auth/login", data=form)

    assert statuses == [401] * 5
    assert response.status_code == 429
    error = response.json()["error"]
    assert error["code"] == "RATE_LIMITED"
    assert error["message"].startswith("Too many requests.")
    assert 1 <= error["details"]["retry_after_seconds"] <= 60
    assert response.headers["retry-after"] == str(error["details"]["retry_after_seconds"])


def test_credential_routes_share_one_limit(db_client: TestClient) -> None:
    form = {"username": "ana@example.com", "password": "wrong-password"}
    for _ in range(5):
        db_client.post("/api/v1/auth/login", data=form)

    body = {"email": "new@example.com", "password": "long-enough-1", "display_name": "N"}
    assert db_client.post("/api/v1/auth/register", json=body).status_code == 429


def test_refreshes_do_not_use_up_the_login_limit(db_client: TestClient) -> None:
    # Regression: page reloads refresh the session; they must not block a later login.
    for _ in range(10):
        db_client.post("/api/v1/auth/refresh", json=GARBAGE)

    form = {"username": "ana@example.com", "password": "wrong-password"}
    assert db_client.post("/api/v1/auth/login", data=form).status_code == 401


def test_session_routes_have_their_own_larger_limit(db_client: TestClient) -> None:
    limit = get_settings().auth_session_rate_limit_per_minute
    assert limit == 30

    statuses = [
        db_client.post("/api/v1/auth/refresh", json=GARBAGE).status_code for _ in range(limit)
    ]
    response = db_client.post("/api/v1/auth/logout", json=GARBAGE)

    assert set(statuses) == {401}
    assert response.status_code == 429
    error = response.json()["error"]
    assert error["code"] == "RATE_LIMITED"
    assert response.headers["retry-after"] == str(error["details"]["retry_after_seconds"])


def test_other_routes_are_not_limited(db_client: TestClient) -> None:
    for _ in range(5):
        db_client.post("/api/v1/auth/login", data={"username": "a@b.co", "password": "x"})

    assert db_client.get("/api/v1/health").status_code == 200
    assert db_client.get("/api/v1/users/me").status_code == 401
