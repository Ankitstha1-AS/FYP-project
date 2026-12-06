"""Movie catalogue response schemas."""

from pydantic import BaseModel, ConfigDict


class MovieSummary(BaseModel):
    """Compact movie shown in lists."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    year: int | None
    genres: list[str]
    poster_path: str | None


class MovieDetail(MovieSummary):
    """Full movie record for the detail page."""

    ml_movie_id: int
    imdb_id: str | None
    tmdb_id: int | None
    overview: str | None
