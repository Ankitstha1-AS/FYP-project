# System Architecture

CineMatch is a **modular monolith with offline training** (ADR 0001). One FastAPI service
handles every request, and a separate ML container trains models. The only thing the two share
is the model registry directory.

## Components

```mermaid
flowchart LR
    subgraph Client
        B["Browser<br/>React 18 + TypeScript SPA"]
    end

    subgraph Online["Online serving"]
        N["nginx<br/>TLS, /api proxy<br/>(production)"]
        API["FastAPI service<br/>routers → services → repositories"]
        REC["Recommender<br/>loader · engine · explain<br/>(in memory)"]
        DB[("PostgreSQL 16<br/>users, movies, ratings,<br/>feedback, watchlist, logs,<br/>model_versions")]
    end

    subgraph Offline["Offline (never inside a request)"]
        ML["ml container<br/>ingest → preprocess → split →<br/>train → evaluate → export"]
        REG[("model_registry/<br/>vNNN/ artifacts +<br/>manifest.json")]
        RAW[("ml/data/raw<br/>MovieLens")]
    end

    TMDB["TMDB API<br/>(posters, overviews)"]

    B -->|HTTPS JSON /api/v1| N --> API
    API --> DB
    API --> REC
    REC -->|load at startup /<br/>admin activate| REG
    RAW --> ML -->|write new version| REG
    API -.->|cache command, offline| TMDB
```

## Layers inside the API

```mermaid
flowchart TB
    R["Routers (app/api/v1/routers)<br/>HTTP only: parse, call one service, return a schema"]
    S["Services (app/services)<br/>business rules; no SQL, no Request/Response"]
    P["Repositories (app/repositories)<br/>all database queries"]
    E["Recommender (app/recommender)<br/>pure scoring on loaded artifacts"]
    D[("PostgreSQL")]
    R --> S
    S --> P --> D
    S --> E
```

A layer only calls the layer directly below it (AGENTS.md §5.1). Cross-cutting pieces live in
`app/core`: settings (`config.py`, the only place environment variables are read), structured
JSON logging, the error envelope and domain exceptions (`errors.py`), password hashing and JWT
(`security.py`), and the auth rate limiter (`rate_limit.py`). Shared dependencies (DB session,
current user, `admin_only`) are in `app/api/deps.py`.

## Request flow: get recommendations (Phase 3)

1. The router authenticates the user (`get_current_user`) and validates `limit`, `mood` and
   `discovery`.
2. The recommendation service loads the user's ratings and feedback through repositories, and
   maps movie ids to MovieLens ids.
3. The engine scores candidates with the model already in memory, blends content and
   collaborative scores with the adaptive weight α(n_u), removes rated and excluded movies, and
   picks the top N with a heap.
4. The explainer builds a reason for each item from the same signals.
5. The service writes a `recommendation_logs` row (items, model version, latency) and returns
   the list.

No model is trained or loaded during the request. Sequence diagrams follow in Phase 3.

## Model lifecycle

```mermaid
flowchart LR
    T["make train /<br/>admin retrain job"] --> V["model_registry/vNNN<br/>(inactive)"]
    V -->|admin: sync| MV["model_versions row"]
    MV -->|admin: activate<br/>validate + load first| A["Active model<br/>(in memory)"]
    A -->|admin: rollback| P["Previous version"]
```

A version that fails validation is never activated, and the previous model keeps serving. In
production a single Uvicorn worker process holds the model (plan decision D7), so an activation
takes effect for every request at once.

## Deployment views

| Environment | How it runs |
|---|---|
| Development | `make dev`: Podman Compose with `db`, `redis`, `backend` (auto-reload) and `frontend` (Vite). The `ml` service is started only by the `make train`, `make eval`, `make eda` and `make notebook` targets. |
| CI | GitHub Actions: lint, type check, backend tests against a PostgreSQL service container, frontend tests, Docker builds; an ML smoke job from Phase 2. |
| Production (Phase 4) | API, PostgreSQL and nginx on a VM (`infra/docker-compose.prod.yml`); frontend as static files on Vercel or Netlify; `model_registry/` on a persistent volume. |

## Status (December 2026)

| Part | Status |
|---|---|
| Routers, services and repositories for auth, users, movies, ratings, health | Built |
| Database schema (8 tables) and migrations | Built |
| TMDB cache command, MovieLens catalogue seeding | Built |
| Frontend: auth, catalogue, movie page, rating | Built |
| ML container and EDA | Built |
| Recommender (loader, engine, explain), ML pipeline, admin | Phases 2–4 |
