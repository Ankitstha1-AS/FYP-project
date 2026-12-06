"""Rating business logic: a user's own ratings only."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.db.models import Rating
from app.repositories.rating import RatingRepository
from app.schemas.movie import MovieSummary
from app.schemas.pagination import Page
from app.schemas.rating import RatedMovie

MOVIE_NOT_FOUND = "Movie not found."
RATING_NOT_FOUND = "You have not rated this movie."


class RatingService:
    """Create, read, update, delete and list ratings. Commits its own transactions."""

    def __init__(self, db: Session, ratings: RatingRepository | None = None) -> None:
        self.db = db
        self.ratings = ratings or RatingRepository(db)

    def upsert(self, user_id: int, movie_id: int, score: float) -> tuple[Rating, bool]:
        """Create or update the user's rating of a movie.

        Returns:
            The rating and whether it was newly created.

        Raises:
            NotFoundError: if the movie does not exist.
        """
        if not self.ratings.movie_exists(movie_id):
            raise NotFoundError(MOVIE_NOT_FOUND, {"movie_id": movie_id})
        value = Decimal(str(score))
        rating = self.ratings.get(user_id, movie_id)
        created = rating is None
        if rating is None:
            rating = self.ratings.add(user_id, movie_id, value)
        else:
            rating.score = value
        self.db.commit()
        return rating, created

    def get(self, user_id: int, movie_id: int) -> Rating:
        """Return the user's rating of a movie.

        Raises:
            NotFoundError: if the user has not rated it.
        """
        return self._require(user_id, movie_id)

    def delete(self, user_id: int, movie_id: int) -> None:
        """Delete the user's rating of a movie.

        Raises:
            NotFoundError: if the user has not rated it.
        """
        rating = self._require(user_id, movie_id)
        self.ratings.delete(rating)
        self.db.commit()

    def list(self, user_id: int, page: int, page_size: int) -> Page[RatedMovie]:
        """Return one page of the user's ratings, most recently changed first."""
        rows, total = self.ratings.list_for_user(user_id, page_size, (page - 1) * page_size)
        items = [
            RatedMovie(
                movie=MovieSummary.model_validate(movie),
                score=float(rating.score),
                updated_at=rating.updated_at,
            )
            for rating, movie in rows
        ]
        return Page[RatedMovie](items=items, total=total, page=page, page_size=page_size)

    def _require(self, user_id: int, movie_id: int) -> Rating:
        rating = self.ratings.get(user_id, movie_id)
        if rating is None:
            raise NotFoundError(RATING_NOT_FOUND, {"movie_id": movie_id})
        return rating
