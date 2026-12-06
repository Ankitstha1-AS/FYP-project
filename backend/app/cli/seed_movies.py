"""Seed the `movies` table from MovieLens `movies.csv` and `links.csv`.

Only the `movies` table is written. Re-running is idempotent: rows are upserted on
`ml_movie_id`, so existing rows are updated rather than duplicated.

Usage:
    python -m app.cli.seed_movies --data-dir ml/data/raw/ml-latest-small
"""

import argparse
import csv
import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.models.movie import Movie
from app.db.session import SessionLocal

logger = get_logger(__name__)

BATCH_SIZE = 1000
NO_GENRES_LABEL = "(no genres listed)"
_TITLE_YEAR_RE = re.compile(r"^(?P<title>.*)\((?P<year>\d{4})\)$")


def parse_title(raw: str) -> tuple[str, int | None]:
    """Split a MovieLens title into its display title and release year.

    Only a trailing "(YYYY)" is treated as the year, so titles that contain year-like
    text (for example "1984 (1984)") keep the inner text in the title.

    Args:
        raw: The title as written in movies.csv, e.g. "Toy Story (1995)".

    Returns:
        A tuple of (title, year). The year is None when no trailing year is present.
    """
    text = raw.strip()
    match = _TITLE_YEAR_RE.match(text)
    if match is None:
        return " ".join(text.split()), None
    title = " ".join(match.group("title").split())
    return title, int(match.group("year"))


def parse_genres(raw: str) -> list[str]:
    """Split a pipe-separated genre string into a list of genres.

    Args:
        raw: The genres field, e.g. "Adventure|Animation" or "(no genres listed)".

    Returns:
        The genre names in file order; an empty list when none are listed.
    """
    text = raw.strip()
    if not text or text == NO_GENRES_LABEL:
        return []
    return [genre.strip() for genre in text.split("|") if genre.strip()]


def format_imdb_id(raw: str) -> str | None:
    """Convert a numeric IMDb id from links.csv into the "tt" form.

    Args:
        raw: The imdbId field, e.g. "114709".

    Returns:
        The IMDb id such as "tt0114709", or None when the field is empty.
    """
    text = raw.strip()
    if not text:
        return None
    return f"tt{text.zfill(7)}"


def parse_tmdb_id(raw: str) -> int | None:
    """Parse a TMDB id from links.csv.

    Args:
        raw: The tmdbId field, e.g. "862"; may be blank.

    Returns:
        The integer TMDB id, or None when the field is empty.
    """
    text = raw.strip()
    if not text:
        return None
    return int(text)


def _read_csv(path: Path) -> Iterator[dict[str, str]]:
    """Yield each row of a CSV file as a dict keyed by its header."""
    with path.open(newline="", encoding="utf-8") as handle:
        yield from csv.DictReader(handle)


def _load_links(path: Path) -> dict[int, tuple[str | None, int | None]]:
    """Map each MovieLens id to its (imdb_id, tmdb_id), dropping duplicate TMDB ids.

    The UNIQUE constraint on `tmdb_id` means only the first movie that claims a TMDB id
    keeps it; later claimants get None and a warning is logged.

    Args:
        path: Path to links.csv.

    Returns:
        A dict from ml_movie_id to (imdb_id, tmdb_id).
    """
    links: dict[int, tuple[str | None, int | None]] = {}
    tmdb_owner: dict[int, int] = {}
    for row in _read_csv(path):
        ml_id = int(row["movieId"])
        tmdb_id = parse_tmdb_id(row["tmdbId"])
        if tmdb_id is not None:
            if tmdb_id in tmdb_owner:
                logger.warning(
                    "duplicate tmdbId %d for movieId %d; kept on movieId %d",
                    tmdb_id,
                    ml_id,
                    tmdb_owner[tmdb_id],
                )
                tmdb_id = None
            else:
                tmdb_owner[tmdb_id] = ml_id
        links[ml_id] = (format_imdb_id(row["imdbId"]), tmdb_id)
    return links


def _movie_rows(data_dir: Path) -> Iterator[dict[str, Any]]:
    """Yield one row dict per movie in movies.csv, joined with links.csv."""
    links = _load_links(data_dir / "links.csv")
    for row in _read_csv(data_dir / "movies.csv"):
        ml_id = int(row["movieId"])
        title, year = parse_title(row["title"])
        imdb_id, tmdb_id = links.get(ml_id, (None, None))
        yield {
            "ml_movie_id": ml_id,
            "title": title,
            "year": year,
            "genres": parse_genres(row["genres"]),
            "imdb_id": imdb_id,
            "tmdb_id": tmdb_id,
        }


def _batches(rows: Iterable[dict[str, Any]], size: int) -> Iterator[list[dict[str, Any]]]:
    """Group an iterable of rows into lists of at most `size` items."""
    batch: list[dict[str, Any]] = []
    for row in rows:
        batch.append(row)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def _upsert_batch(session: Session, batch: list[dict[str, Any]]) -> None:
    """Insert or update one batch of movies keyed on `ml_movie_id`."""
    stmt = pg_insert(Movie).values(batch)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Movie.ml_movie_id],
        set_={
            "title": stmt.excluded.title,
            "year": stmt.excluded.year,
            "genres": stmt.excluded.genres,
            "imdb_id": stmt.excluded.imdb_id,
            "tmdb_id": stmt.excluded.tmdb_id,
            "updated_at": func.now(),
        },
    )
    session.execute(stmt)


def seed_movies(session: Session, data_dir: Path) -> int:
    """Upsert every movie from the MovieLens CSVs in `data_dir` and commit.

    Args:
        session: Session to write through; the caller owns its lifecycle.
        data_dir: Directory containing movies.csv and links.csv.

    Returns:
        The number of movie rows upserted.
    """
    total = 0
    for batch in _batches(_movie_rows(data_dir), BATCH_SIZE):
        _upsert_batch(session, batch)
        total += len(batch)
    session.commit()
    logger.info("upserted %d movies from %s", total, data_dir)
    return total


def _build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the seeding command."""
    parser = argparse.ArgumentParser(description="Seed the movies table from MovieLens CSVs.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        required=True,
        help="directory containing movies.csv and links.csv",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the seeder from the command line.

    Args:
        argv: Command-line arguments; defaults to sys.argv when None.

    Returns:
        Process exit code (0 on success).
    """
    configure_logging(get_settings().log_level)
    args = _build_parser().parse_args(argv)
    with SessionLocal() as session:
        seed_movies(session, args.data_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
