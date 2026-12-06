"""Auth endpoints: register, login, refresh, logout. All rate limited per client IP."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import get_auth_service
from app.core.rate_limit import limit_auth_requests
from app.schemas.auth import RefreshTokenRequest, RegisterRequest, TokenPair
from app.schemas.user import UserRead
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(limit_auth_requests)])

Service = Annotated[AuthService, Depends(get_auth_service)]


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, service: Service) -> UserRead:
    """Create a viewer account."""
    user = service.register(body.email, body.password, body.display_name)
    return UserRead.model_validate(user)


@router.post("/login", response_model=TokenPair)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], service: Service) -> TokenPair:
    """Exchange email (form field `username`) and password for a token pair."""
    return service.login(form.username, form.password)


@router.post("/refresh", response_model=TokenPair)
def refresh(body: RefreshTokenRequest, service: Service) -> TokenPair:
    """Rotate a refresh token; the presented token stops working."""
    return service.refresh(body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(body: RefreshTokenRequest, service: Service) -> None:
    """Revoke a refresh token. Safe to call more than once."""
    service.logout(body.refresh_token)
