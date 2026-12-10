"""Shared FastAPI dependencies."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.db.models import User
from app.db.session import SessionLocal
from app.services.auth import AuthService
from app.services.rating import RatingService

# auto_error=False so a missing token goes through our own 401 envelope.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_db() -> Generator[Session]:
    """Yield a database session for one request; commits are the service's job."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_auth_service(
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthService:
    """Build the auth service for one request."""
    return AuthService(db, settings)


def get_rating_service(db: Annotated[Session, Depends(get_db)]) -> RatingService:
    """Build the rating service for one request."""
    return RatingService(db)


def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Return the user behind the request's Bearer access token.

    Raises:
        UnauthorizedError: if the token is missing or invalid, or the user is gone or inactive.
    """
    if token is None:
        raise UnauthorizedError("Not authenticated.")
    return service.user_for_access_token(token)


def admin_only(user: Annotated[User, Depends(get_current_user)]) -> User:
    """Allow only users with the `admin` role.

    Raises:
        ForbiddenError: if the current user is not an admin.
    """
    if user.role != "admin":
        raise ForbiddenError("Admin access required.")
    return user
