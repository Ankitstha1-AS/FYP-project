from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import ConflictError, NotFoundError


def _add_route(app: FastAPI, exc: Exception) -> None:
    @app.get("/boom")
    def boom(limit: int = 1) -> None:
        raise exc


def test_domain_error_uses_envelope(app: FastAPI, client: TestClient) -> None:
    _add_route(app, NotFoundError("Movie not found.", {"movie_id": 7}))

    response = client.get("/boom")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Movie not found.", "details": {"movie_id": 7}}
    }


def test_conflict_error_status(app: FastAPI, client: TestClient) -> None:
    _add_route(app, ConflictError("Already rated."))

    assert client.get("/boom").status_code == 409


def test_unknown_route_uses_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_validation_error_uses_envelope(app: FastAPI, client: TestClient) -> None:
    _add_route(app, NotFoundError("unused"))

    response = client.get("/boom", params={"limit": "abc"})

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert body["details"]["errors"][0]["loc"] == ["query", "limit"]


def test_unexpected_error_hides_details(app: FastAPI, client: TestClient) -> None:
    _add_route(app, RuntimeError("secret internals"))

    response = client.get("/boom")

    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "INTERNAL_ERROR",
        "message": "Something went wrong.",
        "details": {},
    }
