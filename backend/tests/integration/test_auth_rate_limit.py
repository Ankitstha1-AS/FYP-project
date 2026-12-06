"""The /auth/* rate limit with the default setting (5 requests per minute per IP)."""

from fastapi.testclient import TestClient

from app.core.config import get_settings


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


def test_limit_is_shared_across_auth_routes(db_client: TestClient) -> None:
    for _ in range(5):
        db_client.post("/api/v1/auth/refresh", json={"refresh_token": "garbage"})

    response = db_client.post("/api/v1/auth/logout", json={"refresh_token": "garbage"})

    assert response.status_code == 429


def test_other_routes_are_not_limited(db_client: TestClient) -> None:
    for _ in range(5):
        db_client.post("/api/v1/auth/refresh", json={"refresh_token": "garbage"})

    assert db_client.get("/api/v1/health").status_code == 200
    assert db_client.get("/api/v1/users/me").status_code == 401
