"""Database tests for the MovieLens movie seeder (writes only the `movies` table)."""

from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.cli.seed_movies import main, seed_movies
from app.db.models import Movie, Rating, User

FAKE_HASH = "not-a-real-hash"
MOVIES_CSV = (
    "movieId,title,genres\n"
    "1,Toy Story (1995),Adventure|Animation|Children|Comedy|Fantasy\n"
    "2,Jumanji (1995),Adventure|Children|Fantasy\n"
    "3,Sabrina (1995),(no genres listed)\n"
)
LINKS_CSV = "movieId,imdbId,tmdbId\n1,0114709,862\n2,0113497,8844\n3,0113228,8844\n"


def _write_dataset(data_dir: Path, movies: str = MOVIES_CSV, links: str = LINKS_CSV) -> Path:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "movies.csv").write_text(movies, encoding="utf-8")
    (data_dir / "links.csv").write_text(links, encoding="utf-8")
    return data_dir


def _movie_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Movie)) or 0


def test_seed_inserts_rows_with_parsed_fields(session: Session, tmp_path: Path) -> None:
    data_dir = _write_dataset(tmp_path / "ds")

    assert seed_movies(session, data_dir) == 3

    toy_story = session.scalars(select(Movie).where(Movie.ml_movie_id == 1)).one()
    assert toy_story.title == "Toy Story"
    assert toy_story.year == 1995
    assert toy_story.genres == ["Adventure", "Animation", "Children", "Comedy", "Fantasy"]
    assert toy_story.imdb_id == "tt0114709"
    assert toy_story.tmdb_id == 862
    assert toy_story.overview is None

    sabrina = session.scalars(select(Movie).where(Movie.ml_movie_id == 3)).one()
    assert sabrina.genres == []
    assert sabrina.imdb_id == "tt0113228"
    assert sabrina.tmdb_id is None  # tmdbId 8844 already belongs to movie 2


def test_seed_twice_is_idempotent_and_updates_changes(session: Session, tmp_path: Path) -> None:
    data_dir = _write_dataset(tmp_path / "ds")
    seed_movies(session, data_dir)

    changed = MOVIES_CSV.replace("Jumanji (1995)", "Jumanji: Welcome (2017)")
    _write_dataset(data_dir, movies=changed)
    seed_movies(session, data_dir)

    assert _movie_count(session) == 3
    jumanji = session.scalars(select(Movie).where(Movie.ml_movie_id == 2)).one()
    assert jumanji.title == "Jumanji: Welcome"
    assert jumanji.year == 2017


def test_seed_preserves_tmdb_display_fields_and_other_tables(
    session: Session, tmp_path: Path
) -> None:
    data_dir = _write_dataset(tmp_path / "ds")
    seed_movies(session, data_dir)
    movie = session.scalars(select(Movie).where(Movie.ml_movie_id == 1)).one()
    movie.overview = "Cached overview"
    session.add(User(email="seed@example.com", password_hash=FAKE_HASH, display_name="Seed"))
    session.flush()
    user = session.scalars(select(User).where(User.email == "seed@example.com")).one()
    session.add(Rating(user_id=user.id, movie_id=movie.id, score=Decimal("4.0")))
    session.flush()

    seed_movies(session, data_dir)

    session.refresh(movie)
    assert movie.overview == "Cached overview"
    assert session.scalar(select(func.count()).select_from(Rating)) == 1


def test_duplicate_tmdb_id_is_kept_only_by_first_movie(session: Session, tmp_path: Path) -> None:
    data_dir = _write_dataset(tmp_path / "ds")

    seed_movies(session, data_dir)

    owners = session.scalars(select(Movie.ml_movie_id).where(Movie.tmdb_id == 8844)).all()
    assert owners == [2]


def test_seed_spans_multiple_batches(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.cli.seed_movies.BATCH_SIZE", 2)
    data_dir = _write_dataset(tmp_path / "ds")

    assert seed_movies(session, data_dir) == 3
    assert _movie_count(session) == 3


def test_main_seeds_using_session_factory(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = _write_dataset(tmp_path / "ds")
    monkeypatch.setattr("app.cli.seed_movies.SessionLocal", lambda: session)

    assert main(["--data-dir", str(data_dir)]) == 0
    assert _movie_count(session) == 3
