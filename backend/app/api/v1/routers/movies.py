"""Movie catalogue endpoints (public)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.schemas.movie import MovieDetail, MovieSummary
from app.schemas.pagination import Page
from app.services import movie_service

router = APIRouter(prefix="/movies", tags=["movies"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=Page[MovieSummary])
def list_movies(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    q: Annotated[str | None, Query(description="Full-text search over title and overview.")] = None,
    genre: Annotated[str | None, Query(description="Exact genre name.")] = None,
    year_from: Annotated[int | None, Query(description="Earliest release year.")] = None,
    year_to: Annotated[int | None, Query(description="Latest release year.")] = None,
) -> Page[MovieSummary]:
    """List movies, optionally searched by text and filtered by genre and year."""
    return movie_service.list_movies(
        db, page=page, page_size=page_size, q=q, genre=genre, year_from=year_from, year_to=year_to
    )


@router.get("/genres", response_model=list[str])
def list_genres(db: DbSession) -> list[str]:
    """List the distinct genre names in the catalogue, sorted."""
    return movie_service.list_genres(db)


@router.get("/{movie_id}", response_model=MovieDetail)
def get_movie(movie_id: int, db: DbSession) -> MovieDetail:
    """Return one movie by id."""
    return MovieDetail.model_validate(movie_service.get_movie(db, movie_id))
