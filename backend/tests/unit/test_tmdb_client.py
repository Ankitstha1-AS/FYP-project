"""Unit tests for the TMDB client; every request goes through httpx.MockTransport."""

import json

import httpx
import pytest

from app.integrations.tmdb import TmdbClient, TmdbError, TmdbMovie


def _client(handler: httpx.MockTransport) -> TmdbClient:
    return TmdbClient("test-key", http=httpx.Client(transport=handler))


def _json_handler(status: int, body: dict[str, object]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, content=json.dumps(body).encode())

    return httpx.MockTransport(handler)


def test_get_movie_parses_overview_and_poster() -> None:
    transport = _json_handler(
        200, {"id": 862, "overview": "A cowboy toy.", "poster_path": "/p.jpg"}
    )

    assert _client(transport).get_movie(862) == TmdbMovie(
        overview="A cowboy toy.", poster_path="/p.jpg"
    )


def test_empty_overview_and_poster_become_none() -> None:
    transport = _json_handler(200, {"overview": "", "poster_path": None})

    assert _client(transport).get_movie(1) == TmdbMovie(overview=None, poster_path=None)


def test_missing_fields_become_none() -> None:
    transport = _json_handler(200, {"id": 1})

    assert _client(transport).get_movie(1) == TmdbMovie(overview=None, poster_path=None)


def test_404_returns_none() -> None:
    transport = _json_handler(404, {"status_message": "not found"})

    assert _client(transport).get_movie(999999) is None


@pytest.mark.parametrize("status", [401, 500, 503])
def test_other_http_errors_raise_tmdb_error(status: int) -> None:
    transport = _json_handler(status, {})

    with pytest.raises(TmdbError):
        _client(transport).get_movie(1)


def test_non_json_body_raises_tmdb_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>oops</html>")

    with pytest.raises(TmdbError):
        _client(httpx.MockTransport(handler)).get_movie(1)


def test_non_object_body_raises_tmdb_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=["not", "an", "object"])

    with pytest.raises(TmdbError):
        _client(httpx.MockTransport(handler)).get_movie(1)


def test_api_key_and_path_are_sent() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"overview": "x", "poster_path": None})

    _client(httpx.MockTransport(handler)).get_movie(862)

    assert len(seen) == 1
    assert seen[0].url.path == "/3/movie/862"
    assert seen[0].url.params["api_key"] == "test-key"
