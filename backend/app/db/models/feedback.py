"""Implicit feedback on recommendations (thumbs up/down, not interested)."""

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

FEEDBACK_KINDS = ("thumbs_up", "thumbs_down", "not_interested")


class Feedback(Base):
    """One feedback event. Append-only, so it has no `updated_at`."""

    __tablename__ = "feedback"
    __table_args__ = (CheckConstraint(f"kind IN {FEEDBACK_KINDS}", name="kind_valid"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id", ondelete="RESTRICT"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
