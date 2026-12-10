# AGENTS.md — CineMatch

> Operating manual for any AI coding agent (and human contributor) working in this repository.
> Read this file fully before making changes. When a rule here conflicts with a habit, **this file wins**.

---

## 1. Project Overview

**CineMatch** is an explainable hybrid movie recommendation web application, built as a Final Year Project
(BIT Hons, Lincoln University College / Phoenix College of Management).

- **What it does:** learns each user's taste from their ratings and recommends what to watch next, with a
  plain-language reason for every suggestion.
- **ML core:** content-based filtering (TF-IDF + cosine) + collaborative filtering (item-KNN, SVD),
  blended by an **adaptive weight** that depends on how many ratings a user has given.
- **Cold start:** new users pick ≥ 3 genres and rate seed movies; zero-rating users get genre-matched popular films.
- **Users:** Viewer (primary), Administrator.
- **Research questions:**
  - **RQ1** — Does the hybrid beat each single model on rating and ranking metrics?
  - **RQ2** — Does the adaptive weight help users with few ratings?
  - **RQ3** — Do users find explanations helpful, and is SUS ≥ 68?

### Success targets (non-negotiable reference values)

| Area | Target |
|---|---|
| Ranking | Hybrid (M5) has the best **NDCG@10** of all models |
| Rating error | Hybrid RMSE lower than every single model; Wilcoxon p < 0.05 |
| Cold start | Hybrid beats collaborative-only models for users with ≤ 5 ratings |
| Explainability | **100%** of recommendations carry a reason |
| Performance | p95 latency of `GET /recommendations` **≤ 500 ms** at 50 concurrent users |
| Quality | Backend test coverage **≥ 70%**; CI green on `main` |
| Usability | SUS **≥ 68** from ≥ 20 participants |

---

## 2. Tech Stack (pinned)

| Layer | Technology | Version / note |
|---|---|---|
| Language (backend, ML) | Python | **3.11** (3.12 allowed) |
| API | FastAPI + Uvicorn | latest stable, pinned in `pyproject.toml` |
| Validation | Pydantic | v2 |
| ORM / migrations | SQLAlchemy 2.0 + Alembic | async engine not required |
| Database | PostgreSQL | **16** |
| Cache (optional) | Redis | 7 |
| ML | scikit-learn, **scikit-surprise==1.1.5**, pandas, NumPy, SciPy, joblib | Surprise is pinned (NumPy 2 build issues in 1.1.4) |
| Frontend | React 18 + TypeScript + Vite | Tailwind CSS, React Query, Recharts |
| Auth | JWT (access + refresh), argon2id (`argon2-cffi`) | |
| Testing | pytest, httpx, coverage · Vitest, React Testing Library · Locust | |
| Quality | Ruff, mypy · ESLint, Prettier · pre-commit | |
| DevOps | Docker, Docker Compose, GitHub Actions | |
| External | TMDB API | **display only** — posters, overviews |

**Do not add or upgrade dependencies without asking.** If a dependency is approved, pin its exact version.

---

## 3. Repository Structure

```
cinematch/
├── backend/                        # FastAPI service (online serving)
│   ├── app/
│   │   ├── main.py                 # app factory, startup: load active model
│   │   ├── api/
│   │   │   ├── deps.py             # shared dependencies (db session, current_user, admin_only)
│   │   │   └── v1/routers/         # auth.py, users.py, movies.py, ratings.py,
│   │   │                           # feedback.py, recommendations.py, admin.py, health.py
│   │   ├── core/                   # config.py (pydantic-settings), security.py, logging.py, errors.py
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   └── models/             # user.py, movie.py, rating.py, feedback.py, watchlist.py,
│   │   │                           # model_version.py, recommendation_log.py
│   │   ├── schemas/                # Pydantic request/response models (one file per resource)
│   │   ├── repositories/           # DB access ONLY — no business logic
│   │   ├── services/               # business logic — no SQL, no HTTP objects
│   │   └── recommender/            # serving-side engine (no training code here)
│   │       ├── loader.py           # load artifacts from model_registry/
│   │       ├── engine.py           # score → blend → rank (heap) → top-N
│   │       ├── explain.py          # build "why recommended" reasons
│   │       └── session_feedback.py # thumbs up/down taste-vector adjustment
│   ├── migrations/                 # Alembic
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── conftest.py
│   ├── pyproject.toml
│   └── Dockerfile
│
├── ml/                             # offline training & evaluation (never runs in a request)
│   ├── configs/                    # data.yaml, train.yaml, eval.yaml
│   ├── src/
│   │   ├── ingest.py               # download/load MovieLens
│   │   ├── preprocess.py           # clean, filter, subset
│   │   ├── split.py                # per-user temporal split
│   │   ├── features.py             # TF-IDF, sparse matrices
│   │   ├── models/
│   │   │   ├── base.py             # Recommender interface (fit / predict / recommend / explain)
│   │   │   ├── baselines.py        # M0 bias baseline, M1 popularity
│   │   │   ├── content.py          # M2 TF-IDF + cosine
│   │   │   ├── item_knn.py         # M3
│   │   │   ├── svd.py              # M4
│   │   │   ├── hybrid.py           # M5 adaptive hybrid
│   │   │   └── clustering.py       # K-Means mood clusters
│   │   ├── evaluate.py             # metrics + experiments
│   │   ├── metrics.py              # RMSE, MAE, P@K, R@K, NDCG@K, coverage, diversity, novelty
│   │   ├── stats.py                # Wilcoxon, bootstrap CIs
│   │   ├── registry.py             # write versioned artifact + manifest.json
│   │   └── cli.py                  # `python -m ml.src.cli train|evaluate|export`
│   ├── notebooks/                  # EDA only — no logic imported elsewhere
│   ├── reports/                    # generated tables (CSV/MD) and plots (PNG) for the report
│   ├── data/                       # gitignored: raw/, processed/
│   └── tests/
│
├── frontend/
│   ├── src/
│   │   ├── api/                    # generated OpenAPI client + React Query hooks
│   │   ├── features/               # auth/, onboarding/, catalog/, movie/, recommendations/,
│   │   │                           # profile/, admin/
│   │   ├── components/             # shared UI (Button, Card, StarRating, MovieCard, …)
│   │   ├── hooks/  lib/  types/  styles/
│   │   ├── pages/  routes.tsx  main.tsx
│   │   └── __tests__/
│   ├── package.json
│   └── Dockerfile
│
├── model_registry/                 # gitignored: v001/, v002/ … each with artifacts + manifest.json
├── infra/                          # docker-compose.yml, docker-compose.prod.yml, nginx.conf
├── scripts/                        # download_movielens.sh, seed_db.py, gen_api_client.sh, backup_db.sh
├── docs/
│   ├── adr/                        # Architecture Decision Records (0001-….md)
│   ├── proposal/  srs/  design/  evaluation/  testing/  user-study/  deployment/
│   └── api.md
├── .github/
│   ├── workflows/ci.yml
│   ├── pull_request_template.md
│   ├── ISSUE_TEMPLATE/
│   └── dependabot.yml
├── AGENTS.md                       # this file
├── README.md
├── CHANGELOG.md
├── Makefile
├── .env.example
├── .pre-commit-config.yaml
├── .editorconfig
└── .gitignore
```

**Placement rule:** if you are unsure where code belongs, follow the layer rules in §5. Never create a new
top-level folder without asking.

---

## 4. Commands

All routine work goes through the `Makefile`. Use these exact commands.

| Task | Command |
|---|---|
| First-time setup | `make setup` (venv, npm install, pre-commit install, copy `.env.example`) |
| Download data | `make data` (MovieLens latest-small, 1M, 25M into `ml/data/raw/`) |
| Start full stack | `make dev` (Docker Compose: db, redis, backend, frontend) |
| Run migrations | `make migrate` (`alembic upgrade head`) |
| New migration | `make migration m="add watchlist table"` |
| Seed database | `make seed` |
| Lint + format | `make lint` / `make format` |
| Type check | `make typecheck` (mypy + `tsc --noEmit`) |
| Backend tests | `make test-backend` |
| Frontend tests | `make test-frontend` |
| All tests + coverage | `make test` |
| Train models | `make train config=ml/configs/train.yaml` |
| Evaluate models | `make eval` (writes to `ml/reports/`) |
| EDA notebook | `make eda` (re-run) · `make notebook` (JupyterLab on :8888) |
| ML tests | `make test-ml` (reports "no ML tests yet" until Phase 2 adds them) |
| Load test | `make loadtest` |
| Regenerate API client | `make api-client` |
| Production build | `make build` |

Before declaring any task finished, run: `make lint && make typecheck && make test`.

---

## 5. Architecture Rules

### 5.1 Layering (backend)

```
router  →  service  →  repository  →  database
              ↓
         recommender (engine, explain)
```

- **Routers:** HTTP only — parse input, call one service, return a schema. No business logic, no SQL.
- **Services:** business logic. No `Request`/`Response` objects, no raw SQL.
- **Repositories:** all database queries. Return ORM models or plain data, never Pydantic responses.
- **Recommender:** pure scoring code. Depends on loaded artifacts, not on the database session.
- A layer may only call the layer directly below it. **Never skip a layer.**

### 5.2 Online / offline separation

- **No model training, fitting or heavy computation inside an HTTP request. Ever.**
- `backend/` must never import from `ml/src/` training modules. The only contract between them is the
  **artifact + `manifest.json`** in `model_registry/`.
- The active model is loaded **once at startup** and hot-swapped only via the admin "activate" endpoint.
- Retraining is triggered by the admin and runs as a background job / separate container.

### 5.3 Model registry contract

Every model version directory `model_registry/vNNN/` contains:

```
manifest.json      # required
content.joblib     # TF-IDF vectorizer + item matrix
item_knn.joblib    # top-k neighbour lists (float32)
svd.joblib         # Surprise SVD model
hybrid.json        # alpha_max, alpha_min, lambda, prior weight
```

`manifest.json` **must** include:
`version`, `created_at`, `git_commit`, `dataset_name`, `dataset_hash`, `split`, `seed`,
`hyperparameters`, `metrics` (all of §7.4), `python_version`, `library_versions`, `is_active`.

### 5.4 API conventions

- Base path: `/api/v1`. Resource names are plural nouns: `/movies`, `/ratings`, `/recommendations`.
- JSON in `snake_case`. Timestamps in ISO 8601 UTC.
- Pagination: `?page=1&page_size=20`, response `{items, total, page, page_size}`.
- Errors: `{ "error": { "code": "RATING_OUT_OF_RANGE", "message": "…", "details": {…} } }`.
- Status codes: 200/201/204 success · 400 validation · 401 unauthenticated · 403 forbidden ·
  404 not found · 409 conflict · 422 schema · 429 rate limited · 500 unexpected.
- Admin routes live under `/api/v1/admin/*` and require the `admin` role.
- Every endpoint has a response model and appears correctly in OpenAPI (`/docs`).
- After any API change: `make api-client` and commit the regenerated frontend client.

### 5.5 Database conventions

- Table names: plural `snake_case` (`users`, `ratings`, `model_versions`).
- Every table has `id`, `created_at`; mutable tables also have `updated_at`.
- Foreign keys indexed. Unique constraint on `(user_id, movie_id)` for `ratings` and `watchlist`.
- Rating values: `NUMERIC(2,1)` with check `0.5 ≤ score ≤ 5.0` and step 0.5.
- **Never edit an applied migration.** Create a new one.
- Full-text search uses a PostgreSQL `tsvector` column with a GIN index on `movies`.

---

## 6. Coding Standards

### 6.1 Python
- Type hints on every function signature; `mypy --strict` must pass for `backend/app` and `ml/src`.
- Formatting and linting by **Ruff** (line length 100). No unused imports, no wildcard imports.
- Configuration only through `app/core/config.py` (pydantic-settings) — never `os.getenv` scattered in code.
- Logging via the structured logger in `core/logging.py`. **No `print()`** outside CLI scripts.
- Raise domain exceptions from `core/errors.py`; convert to HTTP errors only in routers/handlers.
- Functions ≤ ~40 lines; one responsibility each. Docstrings on public functions (Google style).
- NumPy/SciPy: use `float32` for stored matrices; avoid dense user × item matrices.

### 6.2 TypeScript / React
- `strict: true` in `tsconfig`. No `any` unless justified in a comment.
- Feature-folder structure; shared UI only in `components/`.
- Server state through React Query; no ad-hoc `fetch` in components.
- Use the generated API client — never hand-write request types.
- Accessible by default: labelled inputs, keyboard navigation, visible focus, WCAG AA contrast.
- Components are function components with explicit prop types.

### 6.3 Naming
| Item | Convention | Example |
|---|---|---|
| Python modules / functions | `snake_case` | `build_taste_vector()` |
| Python classes | `PascalCase` | `HybridRecommender` |
| Constants | `UPPER_SNAKE` | `DEFAULT_TOP_N = 10` |
| React components | `PascalCase.tsx` | `MovieCard.tsx` |
| Hooks | `useCamelCase` | `useRecommendations` |
| Branches | `feature/…`, `fix/…`, `docs/…` | `feature/cold-start-onboarding` |

---

## 7. Machine Learning Rules

### 7.1 Data
- Primary: **MovieLens 25M** (documented subset of ~1–2M ratings). Benchmark: **MovieLens 1M**.
  Dev/tests: **MovieLens latest-small**.
- Raw data is **never committed**. `make data` downloads it; `dataset_hash` (SHA-256) is recorded.
- Subset filters (min ratings per user/movie, sampled users) live in `ml/configs/data.yaml` and are
  reported in the evaluation report.
- **TMDB data is never used for training or evaluation.** Display only, cached ≤ 6 months.

### 7.2 Splitting and leakage
- **Per-user temporal hold-out:** latest 20% of each user's ratings → test; a further slice of training → validation.
- Global random seed `42` unless the config states otherwise; set seeds for Python, NumPy and Surprise.
- **Hyperparameters are tuned on validation data only. The test set is used once, for the final comparison.**
- Fit TF-IDF vocabulary, popularity stats and biases on **training data only**.

### 7.3 Models (all implement `ml/src/models/base.py`)

| ID | Model | Interface methods |
|---|---|---|
| M0 | Global mean + user/item biases | `fit`, `predict` |
| M1 | Popularity (weighted rating) | `fit`, `recommend` |
| M2 | TF-IDF + cosine (content) | `fit`, `predict`, `recommend`, `explain` |
| M3 | Item-based KNN | `fit`, `predict`, `recommend`, `explain` |
| M4 | SVD (Surprise) | `fit`, `predict`, `recommend` |
| **M5** | **Adaptive hybrid of M2 + M3 + M4** | all four |

Hybrid score: `S(u,i) = α(n_u)·C(u,i) + (1 − α(n_u))·R(u,i)`,
with `α(n_u) = α_min + (α_max − α_min)·exp(−λ·n_u)`. Scores normalised to [0, 1] before blending.

### 7.4 Evaluation (every run reports all of these)
- **Rating:** RMSE, MAE (M0, M2–M5).
- **Ranking:** Precision@K, Recall@K, NDCG@K for K ∈ {5, 10, 20}; relevant = rating ≥ 4.0;
  rank against **all unrated items**, not a sampled subset.
- **Beyond accuracy:** catalogue coverage, intra-list diversity, novelty.
- **Experiments:** cold-start curve (1, 3, 5, 10, 20, 50 revealed ratings) and hybrid-weight sweep (0 → 1, step 0.1).
- **Significance:** paired Wilcoxon signed-rank test + bootstrap 95% CIs over users.
- Every new model must be compared against **M0 or M1**. A model that does not beat its baseline is
  reported honestly, not hidden.

### 7.5 Explanations
- Every recommended item returns `reason: {type, text, evidence[]}`.
  - `type = "content"` → names the highest-rated seen movie(s) and shared tags/genres.
  - `type = "collaborative"` → names the neighbour movie(s) that drove the item-KNN score.
  - `type = "popular"` → cold-start fallback ("Popular in Sci-Fi, a genre you picked").
- Reasons are computed from real model signals — **never templated guesses**.

---

## 8. Security Rules

- **Secrets never enter git.** Use `.env` (gitignored) and keep `.env.example` updated with dummy values.
- Passwords hashed with **argon2id**; never logged, never returned.
- JWT: access token 15 min, refresh token 7 days, signed with `JWT_SECRET` from env; refresh rotation on use.
- Rate limit `/auth/*` (e.g. 5 requests/min/IP). Return 429 with a clear message.
- All input validated by Pydantic; all DB access through the ORM (parameterised).
- CORS restricted to the frontend origin. HTTPS in production.
- Role checks via `admin_only` dependency — never inline role checks in services.
- Users can export and delete their own data (`/users/me/export`, `DELETE /users/me`).
- Review the **OWASP Top 10** checklist in `docs/testing/security-checklist.md` before each release.

### Environment variables (`.env.example`)
```
APP_ENV=development
DATABASE_URL=postgresql+psycopg://cinematch:cinematch@db:5432/cinematch
REDIS_URL=redis://redis:6379/0
JWT_SECRET=change-me
JWT_ACCESS_MINUTES=15
JWT_REFRESH_DAYS=7
AUTH_RATE_LIMIT_PER_MINUTE=5
AUTH_SESSION_RATE_LIMIT_PER_MINUTE=30
TMDB_API_KEY=your-key-here
MODEL_REGISTRY_PATH=/app/model_registry
CORS_ORIGINS=http://localhost:5173
```

---

## 9. Testing Rules

| Layer | What must be tested | Tool |
|---|---|---|
| ML metrics | Each metric against hand-computed examples | pytest |
| ML models | `fit` / `recommend` on latest-small fixture; determinism with fixed seed | pytest |
| Recommender engine | Blend, rank, rated-item exclusion, cold-start fallback, reasons present | pytest |
| Services | Business rules with repositories mocked | pytest |
| API | Every endpoint: success, auth failure, validation failure | pytest + httpx |
| Frontend | Onboarding flow, rating widget, recommendation list, admin activate | Vitest + RTL |
| Performance | `GET /recommendations` p95 ≤ 500 ms at 50 users | Locust |

- Backend coverage **≥ 70%** (CI fails below).
- **Every bug fix includes a regression test.**
- Tests are deterministic: no network calls (mock TMDB), fixed seeds, isolated test database.

---

## 10. Git Workflow

- Branches: `main` (release, protected) · `dev` (integration) · `feature/*`, `fix/*`, `docs/*`.
- **Conventional Commits:** `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `perf:`, `ci:`.
  Example: `feat(recommender): add adaptive alpha schedule`.
- Target **3–5 meaningful commits per week**; supervisor is a repository collaborator.
- One logical change per commit. Never commit generated data, model files or `.env`.
- PRs into `dev` must pass CI and complete the PR template checklist.
- Update `CHANGELOG.md` (Keep a Changelog format) for every user-visible change.

### CI pipeline (`.github/workflows/ci.yml`)
1. Ruff + ESLint/Prettier check
2. mypy + `tsc --noEmit`
3. Backend tests with coverage gate (≥ 70%) against a PostgreSQL service container
4. Frontend tests
5. ML smoke test: train + evaluate on latest-small
6. Docker build for backend and frontend

---

## 11. Definition of Done

A task is done only when **all** are true:

- [ ] Code follows §5–§8 and sits in the correct layer/folder
- [ ] `make lint && make typecheck && make test` pass locally
- [ ] New or changed behaviour has tests; coverage not reduced
- [ ] API changes reflected in OpenAPI and regenerated frontend client
- [ ] Migrations created for schema changes and applied cleanly on an empty DB
- [ ] Docs updated (README, `docs/`, ADR if a design decision changed)
- [ ] `CHANGELOG.md` entry added
- [ ] No secrets, data files or model artifacts committed

---

## 12. Agent Boundaries

### Always
- Read the relevant section of this file and existing code before writing new code.
- Prefer small, reviewable changes; explain what changed and why.
- Keep the evaluation honest — report metrics as measured.

### Ask first
- Adding, removing or upgrading a dependency
- Changing the database schema of existing tables
- Changing a public API contract or the model registry contract (§5.3)
- Changing evaluation protocol, metrics or split strategy (§7.2–7.4)
- Creating new top-level folders

### Never
- Train or fit models inside an HTTP request
- Use the test set for tuning or model selection
- Edit applied migrations or rewrite `main` history
- Commit secrets, raw data, `model_registry/` contents or `.env`
- Use TMDB data for training
- Disable tests, lint rules or type checks to make CI pass
- Fabricate metrics, references or results

---

## 13. Skills and Playbooks

### 13.1 Skills required to complete the project

| Skill area | Used for | Phase |
|---|---|---|
| FastAPI, Pydantic, dependency injection | API, validation, auth | 1–4 |
| SQLAlchemy 2.0, Alembic, PostgreSQL FTS | data layer, search | 1 |
| JWT, argon2id, OWASP basics | security | 1, 4 |
| pandas, SciPy sparse matrices | data pipeline | 1–2 |
| scikit-learn (TF-IDF, cosine, K-Means, metrics) | content model, clustering | 2–3 |
| Surprise (SVD, KNN) | collaborative models | 2 |
| Recommender evaluation (P@K, NDCG, temporal split) | evaluation | 2–4 |
| Statistics (Wilcoxon, bootstrap) | significance testing | 4 |
| React, TypeScript, React Query, Tailwind | frontend | 1–4 |
| Recharts | admin dashboard | 4 |
| pytest, Vitest, Locust | testing | all |
| Docker, Compose, GitHub Actions | delivery | 1, 4 |
| Technical writing (APA), UML/DFD/ERD | documentation | all |

### 13.2 Playbook — add an API endpoint
1. Define request/response schemas in `backend/app/schemas/`.
2. Add repository method (DB only) → service method (logic) → router (HTTP only).
3. Protect with `get_current_user` or `admin_only` as needed.
4. Write integration tests: success, 401/403, 422.
5. `make api-client`, use the generated hook in the frontend.
6. Update `docs/api.md` if the endpoint is user-facing.

### 13.3 Playbook — add or change a model
1. Implement the `Recommender` interface in `ml/src/models/`.
2. Add hyperparameters to `ml/configs/train.yaml`; tune on validation only.
3. Add unit tests on latest-small (shape, determinism, no rated items returned).
4. Run `make train` and `make eval`; confirm comparison against M0/M1.
5. Check the new `manifest.json` is complete; export tables/plots to `ml/reports/`.
6. If serving changes, update `backend/app/recommender/loader.py` and its tests.

### 13.4 Playbook — change the database schema
1. Edit models in `backend/app/db/models/`.
2. `make migration m="describe change"`; review the generated script by hand.
3. Run on an empty DB and on a seeded DB; write a downgrade.
4. Update affected repositories, schemas and tests.

### 13.5 Playbook — fix a bug
1. Reproduce with a failing test.
2. Fix at the correct layer.
3. Confirm the test passes and no other test regresses.
4. Commit as `fix(scope): …` with a `CHANGELOG.md` entry.

---

## 14. Phases of Work (16 weeks: 14 Dec 2026 → 4 Apr 2027)

Update the checkboxes as work progresses. Do not start a phase's tasks before the previous phase's
**exit criteria** are met unless the supervisor agrees.

### Phase 1 — Foundation (Weeks 1–4) · Review 1
- [x] Repo scaffold, Makefile, pre-commit, CI skeleton, Docker Compose (db, backend, frontend)
- [x] Config, logging, error handling, health endpoint
- [x] DB models + first migration: users, movies, ratings, feedback, watchlist, model_versions, recommendation_logs
- [x] Auth: register, login, refresh, logout (JWT + argon2id + rate limit)
- [x] MovieLens ingestion + EDA notebook; catalogue seeding; TMDB poster caching
- [x] Catalogue browse, filters, full-text search; movie detail; rating CRUD
- [x] Frontend: auth pages, catalogue, movie page, star rating
- **Exit criteria:** user can register, search, open a movie and rate it; CI green; EDA documented.

### Phase 2 — Core ML (Weeks 5–8) · Review 2
- [ ] Preprocessing + documented subset; per-user temporal split
- [ ] Metrics module with unit tests (RMSE, MAE, P@K, R@K, NDCG@K, coverage, diversity, novelty)
- [ ] M0, M1 baselines
- [ ] M2 TF-IDF + cosine
- [ ] M3 item-KNN, M4 SVD (Surprise 1.1.5 install verified in week 5)
- [ ] Model registry + manifest; `make train` / `make eval`
- [ ] First results table M0–M4 in `ml/reports/`
- **Exit criteria:** reproducible results for M0–M4 on validation; manifest complete.

### Phase 3 — Intelligence (Weeks 9–12) · Review 3
- [ ] M5 adaptive hybrid; tune α_max, α_min, λ on validation
- [ ] Explanations (content, collaborative, popular) with tests
- [ ] Cold-start onboarding (genres + seed ratings) end to end
- [ ] Recommendation service + `GET /recommendations` (top-N, heap, reasons, logging)
- [ ] Thumbs up/down + "not interested" live re-ranking; watchlist
- [ ] Similar-movies row; K-Means mood clusters; discovery slider
- [ ] Cold-start experiment + weight sweep
- **Exit criteria:** explained recommendations live in the UI; hybrid evaluated on validation.

### Phase 4 — Admin, Quality & Release (Weeks 13–16) · Final
- [ ] Admin dashboard: metrics tables/charts, usage stats
- [ ] Retrain trigger (background job), activate, rollback
- [ ] Final test-set evaluation once; Wilcoxon + bootstrap; final results tables and plots
- [ ] Coverage ≥ 70%; Locust load test meets p95 ≤ 500 ms; security checklist
- [ ] Production deployment (API on VM/free tier, frontend on Vercel/Netlify)
- [ ] User study (≥ 20 participants, consented, anonymous): SUS + helpfulness
- [ ] Documentation set complete (see §15); demo video; slides
- **Exit criteria:** deployed system, all targets in §1 measured and reported, final report submitted.

---

## 15. Documentation Deliverables

| Document | Location | Phase |
|---|---|---|
| Project proposal | `docs/proposal/` | done |
| SRS (functional + non-functional requirements, use cases) | `docs/srs/` | 1 |
| System design (architecture, DFD L0–L2, ERD, class, sequence, activity diagrams) | `docs/design/` | 1–2 |
| ADRs | `docs/adr/` | ongoing |
| AI training & evaluation report | `docs/evaluation/` | 4 |
| Test report (unit, integration, load, security) | `docs/testing/` | 4 |
| User study protocol, consent form, results | `docs/user-study/` | 4 |
| Deployment guide | `docs/deployment/` | 4 |
| README (overview, stack, setup, schema, AI details, screenshots, results) | `README.md` | ongoing |
| Final report (APA, Times New Roman) | `docs/final-report/` | 4 |

### Required ADRs (create early)
- `0001-modular-monolith-with-offline-training.md`
- `0002-postgresql-full-text-search.md`
- `0003-surprise-for-collaborative-models.md`
- `0004-adaptive-hybrid-weighting.md`
- `0005-per-user-temporal-split.md`

---

## 16. Data, Licensing and Ethics

- Cite MovieLens: Harper, F. M., & Konstan, J. A. (2015). *ACM TiiS, 5*(4), Article 19.
- MovieLens is for **non-commercial research**; do not redistribute raw files.
- Show the TMDB notice in the footer: *"This product uses the TMDB API but is not endorsed or certified by TMDB."*
- Collect minimum personal data. User-study responses are anonymous and stored separately from accounts.

---

## 17. Troubleshooting

| Problem | Fix |
|---|---|
| `scikit-surprise` fails to build | Ensure `scikit-surprise==1.1.5` and Python 3.10–3.12; use a clean venv. Fallback: custom NumPy SVD in `ml/src/models/svd.py`. |
| Out of memory during training | Reduce subset in `data.yaml`; keep matrices sparse and `float32`; store only top-k neighbours. |
| Recommendations slow | Confirm model loaded at startup, not per request; enable Redis cache; profile `engine.py`. |
| Frontend types out of date | `make api-client` |
| Migration conflict | `alembic heads`, then create a merge migration — never edit old ones. |

---

## 18. Glossary

| Term | Meaning |
|---|---|
| Cold start | A user or item with little or no rating history |
| C(u,i) / R(u,i) | Content score / collaborative score for user u and movie i |
| α(n_u) | Adaptive blending weight based on the user's rating count |
| NDCG@K | Ranking metric rewarding relevant items near the top of the list |
| Manifest | JSON record of a model version's data, parameters, seed and metrics |
| Registry | `model_registry/` — the only source of trained artifacts for serving |

---

*Maintainer: Ankit Shrestha (LC0003002110) · Supervisor: Mr. Sisab Bhattrai · Keep this file current — update it in the same PR as any change it describes.*
