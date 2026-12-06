"""Health check response schema."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness status of the API."""

    status: Literal["ok"]
    version: str
