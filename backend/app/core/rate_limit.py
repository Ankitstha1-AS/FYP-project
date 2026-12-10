"""Fixed-window rate limiting for the auth routes (AGENTS.md §8)."""

import math
import threading
import time
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.errors import RateLimitedError

WINDOW_SECONDS = 60


class FixedWindowRateLimiter:
    """Counts hits per key in fixed windows of `window_seconds`.

    shortcut: in-memory per process, move to Redis when running >1 worker
    """

    def __init__(
        self, window_seconds: int = WINDOW_SECONDS, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._window = -1
        self._counts: dict[str, int] = {}

    def hit(self, key: str, limit: int) -> bool:
        """Record one hit for `key`; return False if it exceeds `limit` in this window."""
        with self._lock:
            window = int(self._clock() // self.window_seconds)
            if window != self._window:  # new window: forget every old count
                self._window = window
                self._counts.clear()
            self._counts[key] = self._counts.get(key, 0) + 1
            return self._counts[key] <= limit

    def seconds_until_reset(self) -> int:
        """Whole seconds until the current window ends (at least 1)."""
        remaining = self.window_seconds - self._clock() % self.window_seconds
        return max(1, math.ceil(remaining))

    def reset(self) -> None:
        """Forget all counts (used by tests to stay independent)."""
        with self._lock:
            self._window = -1
            self._counts.clear()


auth_rate_limiter = FixedWindowRateLimiter()


def _enforce(request: Request, group: str, limit: int) -> None:
    """Count one request for (group, client IP); raise once it exceeds `limit` this minute."""
    client_ip = request.client.host if request.client else "unknown"
    if not auth_rate_limiter.hit(f"{group}:{client_ip}", limit):
        retry_after = auth_rate_limiter.seconds_until_reset()
        raise RateLimitedError(
            f"Too many requests. Try again in {retry_after} seconds.",
            {"retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )


def limit_credential_requests(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> None:
    """FastAPI dependency for login/register: `auth_rate_limit_per_minute` per client IP.

    Raises:
        RateLimitedError: when the client has used up its requests for this minute.
    """
    _enforce(request, "credentials", settings.auth_rate_limit_per_minute)


def limit_session_requests(
    request: Request, settings: Annotated[Settings, Depends(get_settings)]
) -> None:
    """FastAPI dependency for refresh/logout: `auth_session_rate_limit_per_minute` per IP.

    Separate from the credential limit so that page reloads (which refresh the session)
    never lock a user out of logging in.

    Raises:
        RateLimitedError: when the client has used up its requests for this minute.
    """
    _enforce(request, "session", settings.auth_session_rate_limit_per_minute)
