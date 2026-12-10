"""Rating endpoints against the real test database."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import create_token
from app.db.models import Movie, Rating, User

RATINGS = "/api/v1/ratings"


def _user(session: Session, email: str) -> User:
    user = User(email=email, password_hash="x", display_name=email.split("@")[0])  # noqa: S106
    session.add(user)
    session.flush()
    return user


def _auth(user: User) -> dict[str, str]:
    token = create_token(user.id, "access", Settings(app_env="test")).token
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def ana(session: Session) -> User:
    return _user(session, "ana@example.com")


@pytest.fixture
def ben(session: Session) -> User:
    return _user(session, "ben@example.com")


@pytest.fixture
def movies(session: Session) -> list[Movie]:
    rows = [
        Movie(ml_movie_id=i, title=f"Movie {i}", year=2000, genres=["Drama"]) for i in (1, 2, 3)
    ]
    session.add_all(rows)
    session.flush()
    return rows


def test_requires_auth(db_client: TestClient) -> None:
    for method, url in [
        ("GET", RATINGS),
        ("GET", f"{RATINGS}/1"),
        ("PUT", f"{RATINGS}/1"),
        ("DELETE", f"{RATINGS}/1"),
    ]:
        response = db_client.request(method, url, json={"score": 3.0} if method == "PUT" else None)
        assert response.status_code == 401, (method, url)
        assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_create_then_update(db_client: TestClient, ana: User, movies: list[Movie]) -> None:
    url = f"{RATINGS}/{movies[0].id}"

    created = db_client.put(url, json={"score": 4.5}, headers=_auth(ana))
    updated = db_client.put(url, json={"score": 2.0}, headers=_auth(ana))

    assert created.status_code == 201
    assert created.json()["score"] == 4.5
    assert isinstance(created.json()["score"], float)
    assert created.json()["movie_id"] == movies[0].id
    assert updated.status_code == 200
    assert updated.json()["score"] == 2.0
    assert set(updated.json()) == {"movie_id", "score", "created_at", "updated_at"}


def test_get_returns_number(db_client: TestClient, ana: User, movies: list[Movie]) -> None:
    url = f"{RATINGS}/{movies[0].id}"
    db_client.put(url, json={"score": 3.5}, headers=_auth(ana))

    response = db_client.get(url, headers=_auth(ana))

    assert response.status_code == 200
    assert response.json()["score"] == 3.5
    assert isinstance(response.json()["score"], float)


@pytest.mark.parametrize("score", [0, 0.4, 5.5, 3.3, "abc", None])
def test_invalid_score_422(
    db_client: TestClient, ana: User, movies: list[Movie], score: object
) -> None:
    response = db_client.put(f"{RATINGS}/{movies[0].id}", json={"score": score}, headers=_auth(ana))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_put_unknown_movie_404(db_client: TestClient, ana: User) -> None:
    response = db_client.put(f"{RATINGS}/999999", json={"score": 3.0}, headers=_auth(ana))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_get_without_rating_404(db_client: TestClient, ana: User, movies: list[Movie]) -> None:
    response = db_client.get(f"{RATINGS}/{movies[0].id}", headers=_auth(ana))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_delete_then_get_404(db_client: TestClient, ana: User, movies: list[Movie]) -> None:
    url = f"{RATINGS}/{movies[0].id}"
    db_client.put(url, json={"score": 5.0}, headers=_auth(ana))

    deleted = db_client.delete(url, headers=_auth(ana))

    assert deleted.status_code == 204
    assert db_client.get(url, headers=_auth(ana)).status_code == 404
    assert db_client.delete(url, headers=_auth(ana)).status_code == 404


def test_list_pagination_order_and_isolation(
    db_client: TestClient, session: Session, ana: User, ben: User, movies: list[Movie]
) -> None:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    for offset, movie in enumerate(movies):
        session.add(
            Rating(
                user_id=ana.id,
                movie_id=movie.id,
                score=Decimal("3.5"),
                updated_at=base + timedelta(days=offset),
            )
        )
    session.add(Rating(user_id=ben.id, movie_id=movies[0].id, score=Decimal("1.0")))
    session.flush()

    first = db_client.get(RATINGS, params={"page": 1, "page_size": 2}, headers=_auth(ana)).json()
    second = db_client.get(RATINGS, params={"page": 2, "page_size": 2}, headers=_auth(ana)).json()

    assert (first["total"], first["page"], first["page_size"]) == (3, 1, 2)
    assert [i["movie"]["id"] for i in first["items"]] == [movies[2].id, movies[1].id]
    assert [i["movie"]["id"] for i in second["items"]] == [movies[0].id]
    assert first["items"][0]["score"] == 3.5
    assert set(first["items"][0]) == {"movie", "score", "updated_at"}
    ben_list = db_client.get(RATINGS, headers=_auth(ben)).json()
    assert ben_list["total"] == 1
    assert ben_list["items"][0]["score"] == 1.0


def test_other_users_rating_invisible(
    db_client: TestClient, ana: User, ben: User, movies: list[Movie]
) -> None:
    url = f"{RATINGS}/{movies[0].id}"
    db_client.put(url, json={"score": 4.0}, headers=_auth(ben))

    assert db_client.get(url, headers=_auth(ana)).status_code == 404
    assert db_client.delete(url, headers=_auth(ana)).status_code == 404
    assert db_client.get(url, headers=_auth(ben)).status_code == 200


def test_list_page_size_validation(db_client: TestClient, ana: User) -> None:
    assert db_client.get(RATINGS, params={"page_size": 101}, headers=_auth(ana)).status_code == 422
    assert db_client.get(RATINGS, params={"page": 0}, headers=_auth(ana)).status_code == 422
