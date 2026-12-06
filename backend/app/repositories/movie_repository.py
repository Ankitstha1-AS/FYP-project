"""Database queries for the movie catalogue."""

from typing import Any

from sqlalchemy import Select, cast, func, select
from sqlalchemy.dialects.postgresql import REGCONFIG
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.db.models.movie import Movie

SEARCH_CONFIG = "english"


def _tsquery(q: str) -> ColumnElement[object]:
    return func.websearch_to_tsquery(cast(SEARCH_CONFIG, REGCONFIG), q)


def _filtered(
    q: str | None, genre: str | None, year_from: int | None, year_to: int | None
) -> Select[Any]:
    stmt = select(Movie)
    if q:
        stmt = stmt.where(Movie.search_vector.op("@@")(_tsquery(q)))
    if genre is not None:
        stmt = stmt.where(Movie.genres.contains([genre]))
    if year_from is not None:
        stmt = stmt.where(Movie.year >= year_from)
    if year_to is not None:
        stmt = stmt.where(Movie.year <= year_to)
    return stmt


def search_movies(
    db: Session,
    *,
    q: str | None,
    genre: str | None,
    year_from: int | None,
    year_to: int | None,
    limit: int,
    offset: int,
) -> tuple[list[Movie], int]:
    """Return one page of matching movies and the total match count.

    Args:
        db: Active session.
        q: Optional web-style full-text query; orders by relevance when given.
        genre: Optional exact genre the movie must have.
        year_from: Optional inclusive lower release year.
        year_to: Optional inclusive upper release year.
        limit: Page size.
        offset: Rows to skip.

    Returns:
        The page of movies and the total number of matches.
    """
    stmt = _filtered(q, genre, year_from, year_to)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    if q:
        rank = func.ts_rank(Movie.search_vector, _tsquery(q))
        stmt = stmt.order_by(rank.desc(), Movie.title, Movie.id)
    else:
        stmt = stmt.order_by(Movie.title, Movie.id)
    movies = list(db.scalars(stmt.limit(limit).offset(offset)))
    return movies, total


def get_movie(db: Session, movie_id: int) -> Movie | None:
    """Return the movie with this id, or None."""
    return db.get(Movie, movie_id)


def list_genres(db: Session) -> list[str]:
    """Return the sorted distinct genre names in the catalogue."""
    genre = func.unnest(Movie.genres).label("genre")
    sub = select(genre).subquery()
    return list(db.scalars(select(sub.c.genre).distinct().order_by(sub.c.genre)))
