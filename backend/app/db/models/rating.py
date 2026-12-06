"""Explicit star ratings."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UpdatedAtMixin


class Rating(UpdatedAtMixin, Base):
    """A user's 0.5–5.0 star rating of a movie, in half-star steps; one per user and movie."""

    __tablename__ = "ratings"
    __table_args__ = (
        # The unique index leads with user_id, so it also serves as that FK's index.
        UniqueConstraint("user_id", "movie_id"),
        CheckConstraint(
            "score >= 0.5 AND score <= 5.0 AND score * 2 = floor(score * 2)",
            name="score_half_steps",
        ),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id", ondelete="RESTRICT"), index=True)
    score: Mapped[Decimal] = mapped_column(Numeric(2, 1))
