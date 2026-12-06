"""Minimal TMDB API client for display-only fields (overview and poster).

TMDB data is never used for training or evaluation (AGENTS.md §7.1).
"""

from dataclasses import dataclass
from typing import Any

import httpx

BASE_URL = "https://api.themoviedb.org/3"
TIMEOUT_SECONDS = 10.0


class TmdbError(Exception):
    """Raised when TMDB answers with an unexpected status or an unusable body."""


@dataclass(frozen=True)
class TmdbMovie:
    """The display fields cached from a TMDB movie record."""

    overview: str | None
    poster_path: str | None


def _optional_str(value: Any) -> str | None:
    """Return a non-empty string, or None for missing, blank or non-string values."""
    if isinstance(value, str) and value.strip():
        return value
    return None


class TmdbClient:
    """Fetches movie records from TMDB using an API key passed as a query parameter."""

    def __init__(self, api_key: str, http: httpx.Client | None = None) -> None:
        """Create a client.

        Args:
            api_key: TMDB v3 API key, sent as the `api_key` query parameter.
            http: Optional HTTP client; tests inject one backed by `httpx.MockTransport`.
        """
        self._api_key = api_key
        self._http = http or httpx.Client(timeout=TIMEOUT_SECONDS)

    def get_movie(self, tmdb_id: int) -> TmdbMovie | None:
        """Fetch the display fields for one TMDB movie.

        Args:
            tmdb_id: The TMDB movie id.

        Returns:
            The overview and poster path, or None when TMDB reports 404 (not found).

        Raises:
            TmdbError: On any other HTTP error status or a malformed response body.
            httpx.TransportError: On network-level failures (timeouts, connection errors).
        """
        response = self._http.get(
            f"{BASE_URL}/movie/{tmdb_id}",
            params={"api_key": self._api_key},
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise TmdbError(f"TMDB returned HTTP {response.status_code} for movie {tmdb_id}")
        try:
            body = response.json()
        except ValueError as exc:
            raise TmdbError(f"TMDB returned invalid JSON for movie {tmdb_id}") from exc
        if not isinstance(body, dict):
            raise TmdbError(f"TMDB returned an unexpected body for movie {tmdb_id}")
        return TmdbMovie(
            overview=_optional_str(body.get("overview")),
            poster_path=_optional_str(body.get("poster_path")),
        )
