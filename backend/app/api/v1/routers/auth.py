"""Auth endpoints: register, login, refresh, logout.

Rate limited per client IP: login/register share a strict limit; refresh/logout have their own.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import get_auth_service
from app.core.rate_limit import limit_credential_requests, limit_session_requests
from app.schemas.auth import RefreshTokenRequest, RegisterRequest, TokenPair
from app.schemas.user import UserRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

CREDENTIAL_LIMIT = [Depends(limit_credential_requests)]
SESSION_LIMIT = [Depends(limit_session_requests)]

Service = Annotated[AuthService, Depends(get_auth_service)]


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=CREDENTIAL_LIMIT,
)
def register(body: RegisterRequest, service: Service) -> UserRead:
    """Create a viewer account."""
    user = service.register(body.email, body.password, body.display_name)
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenPair, dependencies=CREDENTIAL_LIMIT)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], service: Service) -> TokenPair:
    """Exchange email (form field `username`) and password for a token pair."""
    return service.login(form.username, form.password)


@router.post("/refresh", response_model=TokenPair, dependencies=SESSION_LIMIT)
def refresh(body: RefreshTokenRequest, service: Service) -> TokenPair:
    """Rotate a refresh token; the presented token stops working."""
    return service.refresh(body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=SESSION_LIMIT)
def logout(body: RefreshTokenRequest, service: Service) -> None:
    """Revoke a refresh token. Safe to call more than once."""
    service.logout(body.refresh_token)
