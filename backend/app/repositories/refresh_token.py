"""Database access for refresh tokens."""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import RefreshToken


class RefreshTokenRepository:
    """Queries on the `refresh_tokens` table. No business rules here."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, token: RefreshToken) -> None:
        """Stage a new refresh token row."""
        self.db.add(token)

    def get_by_jti_for_update(self, jti: str) -> RefreshToken | None:
        """Return the token with this `jti`, row-locked so two refreshes cannot both use it."""
        stmt = select(RefreshToken).where(RefreshToken.jti == jti).with_for_update()
        return self.db.scalar(stmt)

    def revoke_all_active(self, user_id: int, revoked_at: datetime) -> None:
        """Mark every not-yet-revoked token of the user as revoked at `revoked_at`."""
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=revoked_at)
        )
