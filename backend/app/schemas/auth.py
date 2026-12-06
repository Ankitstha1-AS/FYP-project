"""Auth request and response schemas."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

# Deliberately simple: one "@", no spaces, a dot in the domain. (No email-validator dependency.)
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

Email = Annotated[str, StringConstraints(max_length=255, pattern=EMAIL_PATTERN)]
Password = Annotated[str, Field(min_length=8, max_length=128)]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RegisterRequest(BaseModel):
    """New account details."""

    email: Email
    password: Password
    display_name: DisplayName

    @field_validator("email", mode="before")
    @classmethod
    def _normalise_email(cls, value: object) -> object:
        """Trim and lowercase so one address maps to one account."""
        return value.strip().lower() if isinstance(value, str) else value


class RefreshTokenRequest(BaseModel):
    """A refresh token to rotate or revoke."""

    refresh_token: Annotated[str, Field(min_length=1)]


class TokenPair(BaseModel):
    """Access + refresh tokens issued at login or refresh."""

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  # OAuth2 token kind, not a secret
