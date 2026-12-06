"""User accounts."""

from sqlalchemy import Boolean, CheckConstraint, String, Text, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UpdatedAtMixin

ROLES = ("viewer", "admin")


class User(UpdatedAtMixin, Base):
    """A viewer or administrator. `preferred_genres` holds the cold-start genre picks."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint(f"role IN {ROLES}", name="role_valid"),)

    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), server_default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    preferred_genres: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
