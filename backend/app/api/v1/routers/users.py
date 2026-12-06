"""Endpoints about the signed-in user."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.db.models import User
from app.schemas.user import UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
def read_me(user: Annotated[User, Depends(get_current_user)]) -> UserRead:
    """Return the current user's profile."""
    return UserRead.model_validate(user)
