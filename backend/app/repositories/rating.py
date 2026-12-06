"""Database access for ratings."""

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Movie, Rating


class RatingRepository:
    """Queries on the `ratings` table. No business rules here."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def movie_exists(self, movie_id: int) -> bool:
        """Return whether a movie with this id exists."""
        return self.db.get(Movie, movie_id) is not None

    def get(self, user_id: int, movie_id: int) -> Rating | None:
        """Return the user's rating of the movie, or None."""
        stmt = select(Rating).where(Rating.user_id == user_id, Rating.movie_id == movie_id)
        return self.db.scalar(stmt)

    def add(self, user_id: int, movie_id: int, score: Decimal) -> Rating:
        """Stage and flush a new rating."""
        rating = Rating(user_id=user_id, movie_id=movie_id, score=score)
        self.db.add(rating)
        self.db.flush()
        return rating

    def delete(self, rating: Rating) -> None:
        """Stage deletion of a rating."""
        self.db.delete(rating)

    def list_for_user(
        self, user_id: int, limit: int, offset: int
    ) -> tuple[list[tuple[Rating, Movie]], int]:
        """Return one page of the user's ratings with their movies (newest first) and the total."""
        total = self.db.scalar(select(func.count()).where(Rating.user_id == user_id)) or 0
        stmt = (
            select(Rating, Movie)
            .join(Movie, Movie.id == Rating.movie_id)
            .where(Rating.user_id == user_id)
            .order_by(Rating.updated_at.desc(), Rating.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = [(r, m) for r, m in self.db.execute(stmt)]
        return rows, total
