# Entity–Relationship Design

Source of truth: `backend/app/db/models/` and the Alembic migrations in
`backend/migrations/versions/` (`create_initial_tables`, `add_refresh_tokens_table`). This page
matches `alembic upgrade head` on an empty database (8 tables).

## Diagram

```mermaid
erDiagram
    users ||--o{ ratings : gives
    users ||--o{ feedback : gives
    users ||--o{ watchlist : saves
    users ||--o{ refresh_tokens : holds
    users ||--o{ recommendation_logs : receives
    movies ||--o{ ratings : "is rated in"
    movies ||--o{ feedback : "is the subject of"
    movies ||--o{ watchlist : "is saved in"
    model_versions |o--o{ recommendation_logs : "served"

    users {
        int id PK
        varchar(255) email UK
        varchar(255) password_hash
        varchar(100) display_name
        varchar(20) role "viewer | admin"
        bool is_active
        text[] preferred_genres
        timestamptz created_at
        timestamptz updated_at
    }
    movies {
        int id PK
        int ml_movie_id UK "MovieLens id used by model artifacts"
        varchar(500) title
        smallint year "nullable"
        text[] genres
        varchar(20) imdb_id "nullable"
        int tmdb_id UK "nullable"
        text overview "TMDB, display only"
        varchar(255) poster_path "TMDB, display only"
        timestamptz tmdb_cached_at
        tsvector search_vector "generated, GIN index"
        timestamptz created_at
        timestamptz updated_at
    }
    ratings {
        int id PK
        int user_id FK
        int movie_id FK
        numeric(2_1) score "0.5..5.0, half steps"
        timestamptz created_at
        timestamptz updated_at
    }
    feedback {
        int id PK
        int user_id FK
        int movie_id FK
        varchar(20) kind "thumbs_up | thumbs_down | not_interested"
        timestamptz created_at
    }
    watchlist {
        int id PK
        int user_id FK
        int movie_id FK
        timestamptz created_at
    }
    refresh_tokens {
        int id PK
        int user_id FK
        varchar(64) jti UK
        timestamptz expires_at
        timestamptz revoked_at "nullable"
        timestamptz created_at
    }
    model_versions {
        int id PK
        varchar(20) version UK "v001, v002, ..."
        varchar(500) path
        jsonb manifest
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    recommendation_logs {
        int id PK
        int user_id FK
        int model_version_id FK "nullable"
        jsonb items "[{movie_id, rank, score, reason}]"
        int latency_ms
        timestamptz created_at
    }
```

## Tables

| Table | Purpose | Mutable? |
|---|---|---|
| `users` | Viewer and administrator accounts; `preferred_genres` holds the onboarding genre picks | Yes (`updated_at`) |
| `movies` | Catalogue: MovieLens items plus cached TMDB display fields | Yes |
| `ratings` | Explicit star ratings, one per user and movie | Yes |
| `feedback` | Thumbs up/down and "not interested" events on recommendations | Append-only |
| `watchlist` | Movies a user saved for later, one row per user and movie | Insert/delete only |
| `refresh_tokens` | Issued refresh tokens by `jti` (the token itself is never stored), for rotation and revocation | Only `revoked_at` is set |
| `model_versions` | Registered model versions; `manifest` mirrors `manifest.json` | Yes |
| `recommendation_logs` | One row per served recommendation list, for usage statistics and latency | Append-only |

## Constraints and indexes

Every table has an integer primary key `id` and `created_at` (AGENTS.md §5.5). Constraint names
follow a fixed naming convention (`backend/app/db/base.py`) so migrations stay stable.

| Table | Constraint / index | Rule |
|---|---|---|
| users | `uq_users_email` | One account per email |
| users | `ck_users_role_valid` | `role IN ('viewer', 'admin')`, default `viewer` |
| movies | `uq_movies_ml_movie_id`, `uq_movies_tmdb_id` | One row per MovieLens id and per TMDB id |
| movies | `ix_movies_search_vector` (GIN) | Full-text search over title and overview (ADR 0002) |
| ratings | `uq_ratings_user_id_movie_id` | One rating per user and movie; also serves as the `user_id` index |
| ratings | `ck_ratings_score_half_steps` | `0.5 ≤ score ≤ 5.0` and `score × 2` is a whole number |
| ratings, feedback, watchlist | `ix_<table>_movie_id` | Index on the movie foreign key |
| feedback | `ck_feedback_kind_valid` | `kind IN ('thumbs_up', 'thumbs_down', 'not_interested')` |
| feedback, refresh_tokens, recommendation_logs | `ix_<table>_user_id` | Index on the user foreign key |
| watchlist | `uq_watchlist_user_id_movie_id` | One entry per user and movie |
| refresh_tokens | `uq_refresh_tokens_jti` | Token ids are unique |
| model_versions | `uq_model_versions_version` | Version names are unique |
| model_versions | `uq_model_versions_single_active` (partial unique on `is_active` where true) | **At most one active model** |
| recommendation_logs | `ix_recommendation_logs_model_version_id` | Index on the model foreign key |

## Delete behaviour

| Foreign key | On delete | Why |
|---|---|---|
| `*.user_id → users.id` | CASCADE | Deleting an account removes all of that user's data (FR-08) |
| `ratings / feedback / watchlist .movie_id → movies.id` | RESTRICT | A movie with user data cannot be deleted by accident |
| `recommendation_logs.model_version_id → model_versions.id` | SET NULL | Logs survive removal of an old model version |

## Identifier spaces

Model artifacts refer to movies by **MovieLens id** (`movies.ml_movie_id`). The API and the
database use **`movies.id`**. The recommendation service translates between the two. The
recommender itself never touches the database (AGENTS.md §5.1).

## Planned change

Phase 4 adds a nullable `model_versions.activated_at` so rollback can find the previously
active version (plan decision D4). It arrives as a new migration; applied migrations are never
edited.
