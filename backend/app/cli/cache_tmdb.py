"""Cache TMDB overviews and poster paths for movies with a `tmdb_id`.

TMDB fields are for display only and are cached for at most 180 days (AGENTS.md §7.1).
Only `overview`, `poster_path` and `tmdb_cached_at` are written; every other column is untouched.

Usage:
    python -m app.cli.cache_tmdb --limit 200
"""

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.models.movie import Movie
from app.db.session import SessionLocal
from app.integrations.tmdb import TmdbClient, TmdbError

logger = get_logger(__name__)

CACHE_MAX_AGE_DAYS = 180
COMMIT_EVERY = 50
DEFAULT_LIMIT = 200
DEFAULT_DELAY_SECONDS = 0.05
PLACEHOLDER_API_KEYS = frozenset({"", "your-key-here"})


@dataclass(frozen=True)
class CacheResult:
    """Counts for one cache run."""

    updated: int
    not_found: int
    failed: int


def _stale_movies(session: Session, now: datetime, limit: int) -> list[Movie]:
    """Return up to `limit` movies with a TMDB id whose cache is missing or too old."""
    cutoff = now - timedelta(days=CACHE_MAX_AGE_DAYS)
    stmt = (
        select(Movie)
        .where(
            Movie.tmdb_id.is_not(None),
            or_(Movie.tmdb_cached_at.is_(None), Movie.tmdb_cached_at < cutoff),
        )
        .order_by(Movie.id)
        .limit(limit)
    )
    return list(session.scalars(stmt))


def cache_tmdb(
    session: Session,
    client: TmdbClient,
    limit: int,
    delay: float,
    sleep: Callable[[float], None],
    now: datetime,
) -> CacheResult:
    """Refresh cached TMDB display fields for stale or uncached movies.

    A 404 from TMDB caches empty fields so the movie is not retried on every run. A TMDB or
    network failure leaves the movie unchanged so it is retried on the next run.

    Args:
        session: Session to read and write through; committed every COMMIT_EVERY writes.
        client: TMDB client used for lookups.
        limit: Maximum number of movies to process in this run.
        delay: Seconds to sleep between requests.
        sleep: Sleep function, injected so tests do not wait.
        now: Current time (UTC); used for the staleness cutoff and `tmdb_cached_at`.

    Returns:
        Counts of updated, not-found and failed movies.
    """
    movies = _stale_movies(session, now, limit)
    updated = not_found = failed = writes = 0
    for index, movie in enumerate(movies):
        if index > 0 and delay > 0:
            sleep(delay)
        if movie.tmdb_id is None:  # unreachable: the selection requires a tmdb_id
            continue
        try:
            tmdb_movie = client.get_movie(movie.tmdb_id)
        except (TmdbError, httpx.TransportError) as exc:
            failed += 1
            logger.warning(
                "TMDB lookup failed for tmdb_id %s: %s", movie.tmdb_id, type(exc).__name__
            )
            continue
        if tmdb_movie is None:
            not_found += 1
            movie.overview = None
            movie.poster_path = None
        else:
            updated += 1
            movie.overview = tmdb_movie.overview
            movie.poster_path = tmdb_movie.poster_path
        movie.tmdb_cached_at = now
        writes += 1
        if writes % COMMIT_EVERY == 0:
            session.commit()
    session.commit()
    logger.info("tmdb cache: %d updated, %d not found, %d failed", updated, not_found, failed)
    return CacheResult(updated=updated, not_found=not_found, failed=failed)


def _build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the TMDB cache command."""
    parser = argparse.ArgumentParser(description="Cache TMDB overviews and posters.")
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"maximum number of movies to process (default {DEFAULT_LIMIT})",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help=f"seconds to wait between TMDB requests (default {DEFAULT_DELAY_SECONDS})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the TMDB cache from the command line.

    Args:
        argv: Command-line arguments; defaults to sys.argv when None.

    Returns:
        Process exit code: 0 on success, 2 when TMDB_API_KEY is not configured.
    """
    settings = get_settings()
    configure_logging(settings.log_level)
    args = _build_parser().parse_args(argv)
    api_key = settings.tmdb_api_key.strip()
    if api_key in PLACEHOLDER_API_KEYS:
        logger.error(
            "TMDB_API_KEY is not set. Add your TMDB v3 API key to .env "
            "(copy it from .env.example, then set TMDB_API_KEY=<your key>) and rerun."
        )
        return 2
    client = TmdbClient(api_key)
    with SessionLocal() as session:
        cache_tmdb(
            session,
            client,
            limit=args.limit,
            delay=args.delay,
            sleep=time.sleep,
            now=datetime.now(UTC),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
