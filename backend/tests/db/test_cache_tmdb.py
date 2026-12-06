"""Database tests for the TMDB cache command; all TMDB traffic goes through MockTransport."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cli.cache_tmdb import CacheResult, cache_tmdb, main
from app.core.config import get_settings
from app.db.models import Movie
from app.integrations.tmdb import TmdbClient

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
Outcome = httpx.Response | Exception


def _no_sleep(_seconds: float) -> None:
    """Stand-in for time.sleep so throttled runs finish instantly."""


def _client(
    outcomes: dict[int, Outcome] | None = None, requested: list[int] | None = None
) -> TmdbClient:
    """A TmdbClient whose transport answers 200 unless `outcomes` says otherwise."""
    overrides = outcomes or {}

    def handler(request: httpx.Request) -> httpx.Response:
        tmdb_id = int(request.url.path.rsplit("/", 1)[-1])
        if requested is not None:
            requested.append(tmdb_id)
        outcome = overrides.get(tmdb_id)
        if isinstance(outcome, Exception):
            raise outcome
        if outcome is not None:
            return outcome
        return httpx.Response(
            200, json={"overview": f"overview {tmdb_id}", "poster_path": f"/p{tmdb_id}.jpg"}
        )

    return TmdbClient("test-key", http=httpx.Client(transport=httpx.MockTransport(handler)))


def _movie(
    session: Session,
    ml_id: int,
    tmdb_id: int | None,
    cached_at: datetime | None = None,
    overview: str | None = None,
) -> Movie:
    movie = Movie(
        ml_movie_id=ml_id,
        title=f"Movie {ml_id}",
        year=2000,
        genres=["Drama"],
        imdb_id="tt0000001",
        tmdb_id=tmdb_id,
        overview=overview,
        tmdb_cached_at=cached_at,
    )
    session.add(movie)
    session.flush()
    return movie


def _run(session: Session, client: TmdbClient, limit: int = 200) -> CacheResult:
    return cache_tmdb(session, client, limit=limit, delay=0, sleep=_no_sleep, now=NOW)


def test_selects_only_uncached_or_stale_movies_with_tmdb_id(session: Session) -> None:
    uncached = _movie(session, 9001, 101)
    fresh = _movie(session, 9002, 102, cached_at=NOW - timedelta(days=10), overview="kept")
    stale = _movie(session, 9003, 103, cached_at=NOW - timedelta(days=200))
    no_tmdb = _movie(session, 9004, None)
    requested: list[int] = []

    result = _run(session, _client(requested=requested))

    assert sorted(requested) == [101, 103]
    assert result == CacheResult(updated=2, not_found=0, failed=0)
    assert uncached.tmdb_cached_at == NOW
    assert stale.tmdb_cached_at == NOW
    assert stale.overview == "overview 103"
    assert fresh.tmdb_cached_at == NOW - timedelta(days=10)
    assert fresh.overview == "kept"
    assert no_tmdb.tmdb_cached_at is None


def test_limit_is_respected_and_processes_lowest_ids_first(session: Session) -> None:
    first = _movie(session, 9011, 111)
    second = _movie(session, 9012, 112)
    third = _movie(session, 9013, 113)
    requested: list[int] = []

    result = _run(session, _client(requested=requested), limit=2)

    assert requested == [111, 112]
    assert result.updated == 2
    assert first.tmdb_cached_at == NOW
    assert second.tmdb_cached_at == NOW
    assert third.tmdb_cached_at is None


def test_not_found_clears_fields_and_sets_cached_at(session: Session) -> None:
    movie = _movie(session, 9021, 121, overview="old overview")
    movie.poster_path = "/old.jpg"
    session.flush()

    result = _run(session, _client({121: httpx.Response(404, json={})}))

    assert result == CacheResult(updated=0, not_found=1, failed=0)
    assert movie.tmdb_cached_at == NOW
    assert movie.overview is None
    assert movie.poster_path is None


def test_failure_leaves_movie_uncached_and_others_update(session: Session) -> None:
    broken = _movie(session, 9031, 131)
    healthy = _movie(session, 9032, 132)

    result = _run(session, _client({131: httpx.Response(500, json={})}))

    assert result == CacheResult(updated=1, not_found=0, failed=1)
    assert broken.tmdb_cached_at is None
    assert broken.overview is None
    assert healthy.tmdb_cached_at == NOW
    assert healthy.overview == "overview 132"


def test_transport_error_counts_as_failure(session: Session) -> None:
    broken = _movie(session, 9041, 141)

    result = _run(session, _client({141: httpx.ConnectError("boom")}))

    assert result == CacheResult(updated=0, not_found=0, failed=1)
    assert broken.tmdb_cached_at is None


def test_other_fields_are_untouched(session: Session) -> None:
    movie = _movie(session, 9051, 151)
    before = (movie.ml_movie_id, movie.title, movie.year, movie.genres, movie.imdb_id)

    _run(session, _client())

    after = (movie.ml_movie_id, movie.title, movie.year, movie.genres, movie.imdb_id)
    assert after == before
    assert movie.tmdb_id == 151


def test_commits_every_fifty_writes(session: Session) -> None:
    for offset in range(55):
        _movie(session, 9100 + offset, 1000 + offset)

    result = _run(session, _client(), limit=100)

    assert result.updated == 55
    cached = session.scalar(
        select(Movie.id).where(Movie.ml_movie_id == 9100, Movie.tmdb_cached_at.is_not(None))
    )
    assert cached is not None


def test_throttle_sleeps_between_requests(session: Session) -> None:
    for offset in range(3):
        _movie(session, 9200 + offset, 1200 + offset)
    sleeps: list[float] = []
    record: Callable[[float], None] = sleeps.append

    cache_tmdb(session, _client(), limit=10, delay=0.5, sleep=record, now=NOW)

    assert sleeps == [0.5, 0.5]


@pytest.fixture
def missing_api_key(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.mark.parametrize("value", ["", "your-key-here"])
def test_missing_api_key_exits_with_two(
    monkeypatch: pytest.MonkeyPatch, missing_api_key: None, value: str
) -> None:
    monkeypatch.setenv("TMDB_API_KEY", value)
    get_settings.cache_clear()

    assert main(["--limit", "5"]) == 2
