"""Rating request and response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.movie import MovieSummary

MIN_SCORE = 0.5
MAX_SCORE = 5.0


class RatingIn(BaseModel):
    """Body of `PUT /ratings/{movie_id}`."""

    score: float

    @field_validator("score")
    @classmethod
    def _half_star(cls, value: float) -> float:
        if not MIN_SCORE <= value <= MAX_SCORE or (value * 2) % 1 != 0:
            raise ValueError("score must be between 0.5 and 5.0 in steps of 0.5")
        return value


class RatingOut(BaseModel):
    """One of the current user's ratings."""

    model_config = ConfigDict(from_attributes=True)

    movie_id: int
    score: float
    created_at: datetime
    updated_at: datetime


class RatedMovie(BaseModel):
    """A movie together with the current user's score for it."""

    movie: MovieSummary
    score: float
    updated_at: datetime
