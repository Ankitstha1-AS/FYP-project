"""Log of served recommendation lists, for usage stats and latency checks."""

from typing import Any

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RecommendationLog(Base):
    """One served list. `items` = [{movie_id, rank, score, reason}, ...]. Append-only."""

    __tablename__ = "recommendation_logs"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL"), index=True
    )
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    latency_ms: Mapped[int] = mapped_column(Integer)
