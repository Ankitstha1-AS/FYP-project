"""Account registration, login, token rotation and logout (AGENTS.md §8)."""

from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import (
    create_token,
    decode_token,
    dummy_password_hash,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.db.models import RefreshToken, User
from app.repositories.refresh_token import RefreshTokenRepository
from app.repositories.user import UserRepository
from app.schemas.auth import TokenPair

EMAIL_TAKEN_MESSAGE = "An account with this email already exists."
BAD_CREDENTIALS_MESSAGE = "Incorrect email or password."
INVALID_REFRESH_MESSAGE = "Invalid or expired refresh token."
INVALID_USER_MESSAGE = "User not found or inactive."


def normalise_email(email: str) -> str:
    """Trim and lowercase an email address."""
    return email.strip().lower()


class AuthService:
    """Business rules for authentication. Commits its own transactions."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        users: UserRepository | None = None,
        tokens: RefreshTokenRepository | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.users = users or UserRepository(db)
        self.tokens = tokens or RefreshTokenRepository(db)

    def register(self, email: str, password: str, display_name: str) -> User:
        """Create a viewer account.

        Raises:
            ConflictError: if the email is already registered.
        """
        email = normalise_email(email)
        if self.users.get_by_email(email) is not None:
            raise ConflictError(EMAIL_TAKEN_MESSAGE)
        user = User(email=email, password_hash=hash_password(password), display_name=display_name)
        try:
            self.users.add(user)
        except IntegrityError as exc:  # lost a race with a concurrent registration
            self.db.rollback()
            raise ConflictError(EMAIL_TAKEN_MESSAGE) from exc
        self.db.commit()
        return user

    def login(self, email: str, password: str) -> TokenPair:
        """Check credentials and issue a token pair.

        Raises:
            UnauthorizedError: one generic error for unknown email, wrong password or inactive user.
        """
        user = self.users.get_by_email(normalise_email(email))
        if user is None:
            verify_password(dummy_password_hash(), password)  # same work as a real check
            raise UnauthorizedError(BAD_CREDENTIALS_MESSAGE)
        if not verify_password(user.password_hash, password) or not user.is_active:
            raise UnauthorizedError(BAD_CREDENTIALS_MESSAGE)
        if password_needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
        pair = self._issue_pair(user.id)
        self.db.commit()
        return pair

    def refresh(self, refresh_token: str) -> TokenPair:
        """Rotate a refresh token: revoke it and issue a new pair.

        Presenting an already-revoked token is treated as theft: every active refresh token
        of that user is revoked, so the attacker and the victim both have to log in again.

        Raises:
            UnauthorizedError: if the token is invalid, expired, unknown, revoked or its user
                is gone or inactive.
        """
        claims = decode_token(refresh_token, "refresh", self.settings)
        stored = self.tokens.get_by_jti_for_update(claims.jti)
        if stored is None or stored.user_id != claims.user_id:
            raise UnauthorizedError(INVALID_REFRESH_MESSAGE)
        now = datetime.now(UTC)
        if stored.revoked_at is not None:
            self.tokens.revoke_all_active(stored.user_id, now)
            self.db.commit()
            raise UnauthorizedError(INVALID_REFRESH_MESSAGE)
        user = self.users.get(stored.user_id)
        if stored.expires_at <= now or user is None or not user.is_active:
            raise UnauthorizedError(INVALID_REFRESH_MESSAGE)
        stored.revoked_at = now
        pair = self._issue_pair(user.id)
        self.db.commit()
        return pair

    def logout(self, refresh_token: str) -> None:
        """Revoke a refresh token. Revoking an already-revoked token is a no-op.

        Raises:
            UnauthorizedError: if the token is not a valid, unexpired refresh token.
        """
        claims = decode_token(refresh_token, "refresh", self.settings)
        stored = self.tokens.get_by_jti_for_update(claims.jti)
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(UTC)
            self.db.commit()

    def user_for_access_token(self, access_token: str) -> User:
        """Return the active user an access token belongs to.

        Raises:
            UnauthorizedError: if the token is invalid or its user is gone or inactive.
        """
        claims = decode_token(access_token, "access", self.settings)
        user = self.users.get(claims.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError(INVALID_USER_MESSAGE)
        return user

    def _issue_pair(self, user_id: int) -> TokenPair:
        """Sign a new access + refresh pair and stage the refresh token row."""
        access = create_token(user_id, "access", self.settings)
        refresh = create_token(user_id, "refresh", self.settings)
        self.tokens.add(
            RefreshToken(user_id=user_id, jti=refresh.jti, expires_at=refresh.expires_at)
        )
        return TokenPair(access_token=access.token, refresh_token=refresh.token)
