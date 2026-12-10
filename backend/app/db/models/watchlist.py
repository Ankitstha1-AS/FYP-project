"""Movies a user saved to watch later."""

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WatchlistItem(Base):
    """A saved movie; one per user and movie. Added or removed, never edited."""

    __tablename__ = "watchlist"
    # The unique index leads with user_id, so it also serves as that FK's index.
    __table_args__ = (UniqueConstraint("user_id", "movie_id"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id", ondelete="RESTRICT"), index=True)
