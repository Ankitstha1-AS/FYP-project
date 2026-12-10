# CineMatch API

The full, always-current reference is the OpenAPI page served by the backend at
<http://localhost:8000/docs>. This page summarises the user-facing endpoints and the shared
conventions (AGENTS.md §5.4). Update it whenever an endpoint is added or changed.

## Conventions

- Base path `/api/v1`; JSON in `snake_case`; timestamps in ISO 8601 UTC.
- Auth: send `Authorization: Bearer <access_token>`. Access tokens last 15 minutes, and refresh
  tokens last 7 days and rotate on use.
- Pagination: `?page=1&page_size=20` (page size 1–100) → `{items, total, page, page_size}`.
- Errors always use one envelope:
  `{"error": {"code": "NOT_FOUND", "message": "Movie not found.", "details": {...}}}`.
  Codes in use: `BAD_REQUEST`, `INVALID_YEAR_RANGE`, `UNAUTHORIZED` (401), `FORBIDDEN` (403),
  `NOT_FOUND` (404), `CONFLICT` (409), `VALIDATION_ERROR` (422), `RATE_LIMITED` (429, with a
  `Retry-After` header and `details.retry_after_seconds`), `INTERNAL_ERROR` (500).

## Endpoints (Phase 1)

| Method and path | Auth | Purpose | Success |
|---|---|---|---|
| `GET /health` | – | Service status and app version: `{status, version}` | 200 |
| `POST /auth/register` | – | Create a viewer: `{email, password (8–128), display_name}` → `UserRead` | 201 |
| `POST /auth/login` | – | Form fields `username` (the email) and `password` → `{access_token, refresh_token, token_type}` | 200 |
| `POST /auth/refresh` | – | `{refresh_token}` → a new token pair; the old refresh token stops working | 200 |
| `POST /auth/logout` | – | `{refresh_token}` → revokes it (safe to repeat) | 204 |
| `GET /users/me` | Bearer | `UserRead`: `{id, email, display_name, role, preferred_genres, created_at}` | 200 |
| `GET /movies` | – | Catalogue page. Query: `q` (full-text), `genre`, `year_from`, `year_to`, `page`, `page_size` → `Page[MovieSummary]` | 200 |
| `GET /movies/genres` | – | All genre names | 200 |
| `GET /movies/{id}` | – | `MovieDetail`: summary fields plus `ml_movie_id`, `imdb_id`, `tmdb_id`, `overview` | 200 |
| `GET /ratings` | Bearer | Own ratings, most recently changed first → `Page[{movie, score, updated_at}]` | 200 |
| `PUT /ratings/{movie_id}` | Bearer | `{score}` with 0.5–5.0 in half steps; creates (201) or updates (200) | 200 / 201 |
| `GET /ratings/{movie_id}` | Bearer | Own rating of one movie `{movie_id, score, created_at, updated_at}` | 200 |
| `DELETE /ratings/{movie_id}` | Bearer | Remove own rating | 204 |

`MovieSummary` = `{id, title, year, genres, poster_path}`.

Rate limits per client IP: register and login share 5 requests per minute; refresh and logout
share 30 per minute.

Endpoints for recommendations, feedback, watchlist, onboarding and admin arrive in Phases 3–4
(see the plan in `docs/superpowers/plans/`).
