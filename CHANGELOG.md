# Changelog

All notable changes to this project are documented here. Format:
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] - 2026-12-10 — Phase 1: Foundation

### Added
- Project scaffold: backend (FastAPI app factory, settings, JSON logging, error envelope,
  `GET /api/v1/health`), frontend (React + Vite + Tailwind placeholder page with TMDB notice),
  Podman Compose stack (PostgreSQL, Redis, backend, frontend), Makefile, CI workflow, ADR 0001.
- ADRs 0002–0005 (full-text search, Surprise, adaptive hybrid weighting, temporal split).
- Database layer: SQLAlchemy models and first Alembic migration for users, movies, ratings,
  feedback, watchlist, model_versions and recommendation_logs (half-star rating check, unique
  user/movie pairs, single active model version, full-text search vector with GIN index).
- `make migrate` and `make migration m="..."`.
- Catalogue API: `GET /api/v1/movies` (pagination, full-text search, genre and year filters), `GET /api/v1/movies/genres`, `GET /api/v1/movies/{id}`.
- MovieLens latest-small download (`make data`, `scripts/download_movielens.sh`) and idempotent
  catalogue seeding of the `movies` table (`make seed`, `python -m app.cli.seed_movies`).
- Auth: `POST /api/v1/auth/register|login|refresh|logout` and `GET /api/v1/users/me` (argon2id,
  JWT access + rotating refresh tokens with reuse detection, 5 requests/min/IP limit on `/auth/*`).
- Ratings API: `PUT|GET|DELETE /api/v1/ratings/{movie_id}` and `GET /api/v1/ratings` (half-star scores, paginated, own ratings only).
- TMDB display cache: `make tmdb` (`python -m app.cli.cache_tmdb --limit 200`) stores overviews and poster paths for movies with a `tmdb_id`, refreshing entries older than 180 days.
- Frontend: sign-in and registration pages, catalogue browse with search, genre/year filters and
  pagination, movie page with a keyboard-accessible half-star rating widget, typed API client
  with automatic token refresh, and a Vite `/api` proxy to the backend.
- Offline ML container (`ml` Compose service, profile `ml`) with `make notebook`, `make eda` and
  `make test-ml`; `make data` now downloads MovieLens latest-small, 1M and 25M (`sets=` to pick).
- MovieLens EDA notebook (`ml/notebooks/01_eda.ipynb`) and findings in `docs/evaluation/eda.md`,
  including the chosen ml-25m training subset (10k users, 20/20 k-core, 1.48M ratings).
- Software requirements specification (`docs/srs/srs.md`), system design (`docs/design/`:
  architecture, ERD, DFD) and the all-phases implementation plan.
- pre-commit hooks (`.pre-commit-config.yaml`): file hygiene, Ruff, Prettier, and a guard that
  blocks committing `.env`, raw data or model artifacts; `make setup` installs them.

### Fixed
- Session refreshes (every page load) no longer use up the 5/min login limit: refresh and logout
  now have their own per-IP limit (`AUTH_SESSION_RATE_LIMIT_PER_MINUTE`, default 30).
- Containers no longer take files away from each other under SELinux: shared mounts (the repo
  root for `ml`, `ml/data`, `model_registry/`) use the shared `z` label; Jupyter binds to
  127.0.0.1 only.
