"""Catalogue business logic."""

from sqlalchemy.orm import Session

from app.core.errors import AppError, NotFoundError
from app.db.models.movie import Movie
from app.repositories import movie_repository
from app.schemas.movie import MovieSummary
from app.schemas.pagination import Page


class InvalidYearRangeError(AppError):
    """`year_from` is after `year_to`."""

    status_code = 400
    code = "INVALID_YEAR_RANGE"


def list_movies(
    db: Session,
    *,
    page: int,
    page_size: int,
    q: str | None = None,
    genre: str | None = None,
    year_from: int | None = None,
    year_to: int | None = None,
) -> Page[MovieSummary]:
    """Return one page of movies, optionally searched and filtered.

    Args:
        db: Active session.
        page: 1-based page number.
        page_size: Items per page.
        q: Optional full-text query (blank is ignored).
        genre: Optional exact genre name.
        year_from: Optional inclusive lower release year.
        year_to: Optional inclusive upper release year.

    Returns:
        A page of movie summaries with the total match count.

    Raises:
        InvalidYearRangeError: If `year_from` is greater than `year_to`.
    """
    if year_from is not None and year_to is not None and year_from > year_to:
        raise InvalidYearRangeError(
            "year_from must not be greater than year_to.",
            {"year_from": year_from, "year_to": year_to},
        )
    movies, total = movie_repository.search_movies(
        db,
        q=(q or "").strip() or None,
        genre=genre,
        year_from=year_from,
        year_to=year_to,
        limit=page_size,
        offset=(page - 1) * page_size,
    )
    return Page[MovieSummary](
        items=[MovieSummary.model_validate(m) for m in movies],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_movie(db: Session, movie_id: int) -> Movie:
    """Return a movie by id.

    Raises:
        NotFoundError: If no such movie exists.
    """
    movie = movie_repository.get_movie(db, movie_id)
    if movie is None:
        raise NotFoundError("Movie not found.", {"movie_id": movie_id})
    return movie


def list_genres(db: Session) -> list[str]:
    """Return the sorted distinct genre names in the catalogue."""
    return movie_repository.list_genres(db)
