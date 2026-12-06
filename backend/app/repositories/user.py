"""Database access for users."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User


class UserRepository:
    """Queries on the `users` table. No business rules here."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, user_id: int) -> User | None:
        """Return the user with this id, or None."""
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Return the user with this (already normalised) email, or None."""
        return self.db.scalar(select(User).where(User.email == email))

    def add(self, user: User) -> User:
        """Insert `user` and flush so its id is set; raises IntegrityError on a duplicate email."""
        self.db.add(user)
        self.db.flush()
        return user
