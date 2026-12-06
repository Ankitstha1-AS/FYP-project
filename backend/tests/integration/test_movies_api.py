import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models.movie import Movie


@pytest.fixture
def movies(session: Session) -> dict[str, Movie]:
    rows = {
        "toy": Movie(
            ml_movie_id=1,
            title="Toy Story",
            year=1995,
            genres=["Animation", "Comedy"],
            overview="A cowboy doll is threatened by a new spaceman toy.",
            poster_path="/toy.jpg",
            imdb_id="tt0114709",
            tmdb_id=862,
        ),
        "heat": Movie(
            ml_movie_id=2,
            title="Heat",
            year=1995,
            genres=["Action", "Crime"],
            overview="A detective hunts a crew of robbers. Toy trucks appear once.",
        ),
        "jumanji": Movie(
            ml_movie_id=3,
            title="Jumanji",
            year=1995,
            genres=["Adventure", "Children"],
            overview="A board game unleashes a jungle.",
        ),
        "inception": Movie(
            ml_movie_id=4,
            title="Inception",
            year=2010,
            genres=["Action", "Sci-Fi"],
            overview="Dream thieves.",
        ),
        "bare": Movie(ml_movie_id=5, title="Zzz Unknown", year=None, genres=[]),
    }
    session.add_all(rows.values())
    session.flush()
    return rows


def _titles(body: dict[str, object]) -> list[str]:
    items = body["items"]
    assert isinstance(items, list)
    return [i["title"] for i in items]


def test_list_default_pagination(db_client: TestClient, movies: dict[str, Movie]) -> None:
    body = db_client.get("/api/v1/movies").json()
    assert (body["total"], body["page"], body["page_size"]) == (5, 1, 20)
    assert _titles(body) == ["Heat", "Inception", "Jumanji", "Toy Story", "Zzz Unknown"]
    assert set(body["items"][0]) == {"id", "title", "year", "genres", "poster_path"}


def test_list_page_and_page_size(db_client: TestClient, movies: dict[str, Movie]) -> None:
    body = db_client.get("/api/v1/movies", params={"page": 2, "page_size": 2}).json()
    assert _titles(body) == ["Jumanji", "Toy Story"]
    assert (body["total"], body["page"], body["page_size"]) == (5, 2, 2)
    past_end = db_client.get("/api/v1/movies", params={"page": 9, "page_size": 2}).json()
    assert past_end["items"] == []
    assert past_end["total"] == 5


def test_search_stems_and_finds(db_client: TestClient, movies: dict[str, Movie]) -> None:
    body = db_client.get("/api/v1/movies", params={"q": "toys"}).json()
    assert body["total"] == 2
    assert "Toy Story" in _titles(body)


def test_search_miss(db_client: TestClient, movies: dict[str, Movie]) -> None:
    body = db_client.get("/api/v1/movies", params={"q": "xylophone"}).json()
    assert body == {"items": [], "total": 0, "page": 1, "page_size": 20}


def test_search_orders_by_relevance(db_client: TestClient, movies: dict[str, Movie]) -> None:
    # Toy Story has "toy" in title and overview; Heat only once in overview.
    body = db_client.get("/api/v1/movies", params={"q": "toy"}).json()
    assert _titles(body) == ["Toy Story", "Heat"]


def test_genre_filter(db_client: TestClient, movies: dict[str, Movie]) -> None:
    body = db_client.get("/api/v1/movies", params={"genre": "Action"}).json()
    assert _titles(body) == ["Heat", "Inception"]
    assert db_client.get("/api/v1/movies", params={"genre": "Act"}).json()["total"] == 0


def test_year_range(db_client: TestClient, movies: dict[str, Movie]) -> None:
    only_2010 = db_client.get("/api/v1/movies", params={"year_from": 2000}).json()
    assert _titles(only_2010) == ["Inception"]
    nineties = db_client.get("/api/v1/movies", params={"year_to": 1999}).json()
    assert nineties["total"] == 3
    exact = db_client.get("/api/v1/movies", params={"year_from": 1995, "year_to": 2010}).json()
    assert exact["total"] == 4


def test_combined_filters(db_client: TestClient, movies: dict[str, Movie]) -> None:
    body = db_client.get(
        "/api/v1/movies", params={"genre": "Action", "year_to": 1999, "q": "toy"}
    ).json()
    assert _titles(body) == ["Heat"]


def test_invalid_year_range_is_400(db_client: TestClient, movies: dict[str, Movie]) -> None:
    resp = db_client.get("/api/v1/movies", params={"year_from": 2000, "year_to": 1990})
    assert resp.status_code == 400
    error = resp.json()["error"]
    assert error["code"] == "INVALID_YEAR_RANGE"
    assert error["details"] == {"year_from": 2000, "year_to": 1990}


def test_page_size_out_of_range_is_422(db_client: TestClient) -> None:
    for size in (0, 101):
        resp = db_client.get("/api/v1/movies", params={"page_size": size})
        assert resp.status_code == 422
        assert resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert db_client.get("/api/v1/movies", params={"page": 0}).status_code == 422


def test_genres_sorted_distinct(db_client: TestClient, movies: dict[str, Movie]) -> None:
    resp = db_client.get("/api/v1/movies/genres")
    assert resp.status_code == 200
    assert resp.json() == [
        "Action",
        "Adventure",
        "Animation",
        "Children",
        "Comedy",
        "Crime",
        "Sci-Fi",
    ]


def test_detail(db_client: TestClient, movies: dict[str, Movie]) -> None:
    movie = movies["toy"]
    resp = db_client.get(f"/api/v1/movies/{movie.id}")
    assert resp.status_code == 200
    assert resp.json() == {
        "id": movie.id,
        "ml_movie_id": 1,
        "title": "Toy Story",
        "year": 1995,
        "genres": ["Animation", "Comedy"],
        "imdb_id": "tt0114709",
        "tmdb_id": 862,
        "overview": "A cowboy doll is threatened by a new spaceman toy.",
        "poster_path": "/toy.jpg",
    }


def test_detail_not_found(db_client: TestClient) -> None:
    resp = db_client.get("/api/v1/movies/999999")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


def test_detail_non_integer_id_is_422(db_client: TestClient) -> None:
    assert db_client.get("/api/v1/movies/abc").status_code == 422


def test_endpoints_in_openapi(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/movies" in paths
    assert "/api/v1/movies/genres" in paths
    assert "/api/v1/movies/{movie_id}" in paths
