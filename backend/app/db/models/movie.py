"""Movie catalogue (MovieLens items plus cached TMDB display fields)."""

from datetime import datetime

from sqlalchemy import Computed, DateTime, Index, Integer, SmallInteger, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UpdatedAtMixin

SEARCH_VECTOR_SQL = "to_tsvector('english', coalesce(title, '') || ' ' || coalesce(overview, ''))"


class Movie(UpdatedAtMixin, Base):
    """A movie. `ml_movie_id` is the MovieLens id that model artifacts refer to.

    TMDB fields (`overview`, `poster_path`, `tmdb_cached_at`) are for display only and
    must never feed training or evaluation (AGENTS.md §7.1).
    """

    __tablename__ = "movies"
    __table_args__ = (Index("ix_movies_search_vector", "search_vector", postgresql_using="gin"),)

    ml_movie_id: Mapped[int] = mapped_column(Integer, unique=True)
    title: Mapped[str] = mapped_column(String(500))
    year: Mapped[int | None] = mapped_column(SmallInteger)
    genres: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    imdb_id: Mapped[str | None] = mapped_column(String(20))
    tmdb_id: Mapped[int | None] = mapped_column(Integer, unique=True)
    overview: Mapped[str | None] = mapped_column(Text)
    poster_path: Mapped[str | None] = mapped_column(String(255))
    tmdb_cached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR, Computed(SEARCH_VECTOR_SQL, persisted=True)
    )
