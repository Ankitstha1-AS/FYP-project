"""Password hashing (argon2id) and JWT encode/decode helpers (AGENTS.md §8)."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Literal

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import Settings
from app.core.errors import UnauthorizedError

JWT_ALGORITHM = "HS256"
REQUIRED_CLAIMS = ["sub", "type", "iat", "exp", "jti"]
INVALID_TOKEN_MESSAGE = "Invalid or expired token."  # noqa: S105  # message, not a secret

TokenType = Literal["access", "refresh"]

_hasher = PasswordHasher()  # argon2id with the library's recommended parameters


def hash_password(password: str) -> str:
    """Return an argon2id hash of `password`."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Return True if `password` matches `password_hash`; never raises on a bad hash."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """Return True if the hash was made with outdated argon2 parameters."""
    return _hasher.check_needs_rehash(password_hash)


@cache
def dummy_password_hash() -> str:
    """A throwaway hash, verified when an email is unknown so login timing does not leak it."""
    return hash_password(uuid.uuid4().hex)


@dataclass(frozen=True)
class IssuedToken:
    """A freshly signed JWT plus the claims the caller may need to persist."""

    token: str
    jti: str
    expires_at: datetime


@dataclass(frozen=True)
class TokenClaims:
    """The verified claims of a decoded JWT."""

    user_id: int
    jti: str
    expires_at: datetime


def create_token(
    user_id: int, token_type: TokenType, settings: Settings, now: datetime | None = None
) -> IssuedToken:
    """Sign an access or refresh token for `user_id` with the configured lifetime."""
    issued_at = now or datetime.now(UTC)
    if token_type == "access":  # noqa: S105  # token kind, not a secret
        lifetime = timedelta(minutes=settings.jwt_access_minutes)
    else:
        lifetime = timedelta(days=settings.jwt_refresh_days)
    expires_at = issued_at + lifetime
    jti = uuid.uuid4().hex
    claims = {
        "sub": str(user_id),
        "type": token_type,
        "iat": issued_at,
        "exp": expires_at,
        "jti": jti,
    }
    token = jwt.encode(claims, settings.jwt_secret, algorithm=JWT_ALGORITHM)
    return IssuedToken(token=token, jti=jti, expires_at=expires_at)


def decode_token(token: str, expected_type: TokenType, settings: Settings) -> TokenClaims:
    """Verify signature, expiry and type of `token`.

    Raises:
        UnauthorizedError: if the token is malformed, expired, badly signed or of another type.
    """
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[JWT_ALGORITHM],
            options={"require": REQUIRED_CLAIMS},
        )
        if claims["type"] != expected_type:
            raise UnauthorizedError(INVALID_TOKEN_MESSAGE)
        return TokenClaims(
            user_id=int(claims["sub"]),
            jti=str(claims["jti"]),
            expires_at=datetime.fromtimestamp(claims["exp"], UTC),
        )
    except (jwt.PyJWTError, ValueError) as exc:
        raise UnauthorizedError(INVALID_TOKEN_MESSAGE) from exc
