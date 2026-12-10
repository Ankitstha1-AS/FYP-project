# CineMatch: All-Phases Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take CineMatch from the current Phase 1 state to a deployed, evaluated, documented release that meets every target in AGENTS.md §1.

**Architecture:** A modular monolith (FastAPI + PostgreSQL) serves recommendations from versioned artifacts in `model_registry/`. Training and evaluation run offline, in a separate `ml` container that the backend never imports. The hybrid blends a content score and a collaborative score (item-KNN + SVD) with an adaptive weight α(n_u). Each served item carries a reason built from the model's real signals.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2.1, Alembic, PostgreSQL 16, scikit-learn, scikit-surprise 1.1.5, pandas, NumPy, SciPy · React 18, TypeScript, Vite, Tailwind, React Query · pytest, Vitest, Locust · Podman Compose, GitHub Actions.

**Spec:** [AGENTS.md](../../../AGENTS.md) (sections cited as §N). Proposal: `docs/proposal/`.

**Calendar (§14):** Phase 1 runs weeks 1–4 (14 Dec 2026 – 10 Jan 2027), Phase 2 weeks 5–8 (11 Jan – 7 Feb), Phase 3 weeks 9–12 (8 Feb – 7 Mar), and Phase 4 weeks 13–16 (8 Mar – 4 Apr).

---

## Decisions needed before the tasks that depend on them

AGENTS.md §12 says to ask before any of these. Each one carries a recommendation. A task that depends on a decision says so in a **Blocked by** line.

| ID | Decision | Recommendation | Blocks |
|---|---|---|---|
| D1 | **New dependencies** (§2): `pyyaml` (ml), `numpy`, `scipy`, `joblib` (backend), `recharts` (frontend), `locust` (backend dev) | Approve all and pin exact versions when they are added. The backend needs NumPy/SciPy/joblib to load artifacts, and `ml/configs/*.yaml` needs a YAML parser. | 2.1, 3.4, 4.4, 4.8 |
| D2 | **Registry contract** (§5.3): (a) `svd.joblib` stores exported NumPy factors (`mu`, `bu`, `bi`, `qi`, `item_ids`, `reg`) instead of a pickled Surprise object; (b) add `popular.joblib` and `clusters.joblib`; (c) add `collab_knn_weight` to `hybrid.json` | Approve. With (a) the backend can score app users (who are never in the training data) by fold-in, and it never needs Surprise or a C compiler. | 2.12, 3.3, 3.13 |
| D3 | **Item-KNN implementation**: our own sparse top-k version instead of Surprise `KNNBaseline` | Approve and amend ADR 0003. Surprise keeps a dense item×item matrix: 10k items × 10k × 8 B ≈ 800 MB. Surprise stays in use for SVD. | 2.9 |
| D4 | **Schema change** on an existing table: add nullable `model_versions.activated_at` | Approve. Rollback needs to know which version was active before the current one. | 4.1 |
| D5 | **Makefile location**: the working tree moved `Makefile` to `scripts/Makefile` unchanged | Restore it at the repo root (§3 and §4 assume `make` runs from the root). | 1.1 |
| D6 | **Catalogue vs model movies** (open, revised after the EDA): the chosen ml-25m subset contains 6,624 of 62,423 movies. (a) Production catalogue = the subset's movies only, so every movie can be recommended; or (b) catalogue = all of ml-25m, with only the subset recommendable, onboarding seeds limited to model movies, and other movies marked in the UI. Dev uses latest-small for both. | (a): simpler, and every rating a study participant gives feeds their recommendations. The 6.6k movies are the most-rated ones, which is what participants mostly search for. | 2.3, 3.8, 4.9 |
| D7 | **Hot-swap with workers**: production runs **one** Uvicorn worker process (sync endpoints still use its thread pool) | Approve, then confirm the choice in the load test (4.8). With several worker processes, `activate` would only swap the model in the one worker that received the request. | 3.4, 4.9 |

Standing deviation, already documented in `frontend/src/api/types.ts`: the frontend API types stay hand-written because the OpenAPI generator dependency was not approved. Every backend schema change updates `types.ts` in the same commit. `make api-client` stays a stub.

---

## Global Constraints

Copied from AGENTS.md. Every task meets all of them.

- Python 3.11 (3.12 allowed); `mypy --strict` passes for `backend/app` and `ml/src`; Ruff, line length 100; no `print()` outside CLI scripts.
- No new or upgraded dependencies without asking; pin exact versions once approved.
- Layering: router → service → repository → database. The recommender is pure, with no DB session. **Never skip a layer.** New backend code follows the class-based pattern of `RatingService` / `RatingRepository`.
- No training, fitting or heavy computation inside an HTTP request. `backend/` never imports `ml/src/`. The only contract between them is the artifacts + `manifest.json`.
- The active model is loaded once at startup and hot-swapped only via the admin activate endpoint.
- API: base `/api/v1`; plural nouns; snake_case JSON; ISO 8601 UTC; pagination `?page=1&page_size=20` → `{items, total, page, page_size}`; errors use `{ "error": { "code", "message", "details" } }`; admin routes under `/api/v1/admin/*` with `admin_only`.
- DB: plural snake_case tables; `id` and `created_at` on every table, `updated_at` on mutable ones; FKs indexed; never edit an applied migration.
- ML: seed `42` for Python, NumPy and Surprise; per-user temporal split, with the latest 20% of each user's ratings as test; tune on validation only; **the test set is used once**; TF-IDF vocabulary, popularity stats and biases fit on training data only; stored matrices are `float32`; no dense user × item matrices; TMDB data is never used in ML.
- Relevance: rating ≥ 4.0. Ranking is against **all unrated items**. K ∈ {5, 10, 20}.
- Hybrid: `S(u,i) = α(n_u)·C(u,i) + (1 − α(n_u))·R(u,i)`, with `α(n_u) = α_min + (α_max − α_min)·exp(−λ·n_u)`, and both scores in [0, 1].
- Every recommendation has `reason: {type, text, evidence[]}` with `type ∈ {"content", "collaborative", "popular"}`, built from real model signals.
- Security: argon2id; JWT access 15 min, refresh 7 days with rotation; `/auth/*` rate limited; CORS restricted to the frontend origin; HTTPS in production.
- Tests are deterministic: no network (mock TMDB), fixed seeds, isolated test DB. Every bug fix includes a regression test. Backend coverage ≥ 70%.
- Conventional Commits; one logical change per commit; feature branches into `dev`; `CHANGELOG.md` entry for every user-visible change; never commit data, model files or `.env`.
- Before a task is done: `make lint && make typecheck && make test` pass.

## Review Focus

These are failure modes the spec implies but no feature test would naturally hit. Each one has a test in the task that owns the code.

1. **Rate limiting behind a reverse proxy.** In production every request reaches Uvicorn from nginx, so `request.client.host` is the proxy's IP. All users would then share one 5/min login budget. Expected: the limit applies per real client IP. Test is in Task 4.9.
2. **Degenerate user profiles.** Examples: a user whose ratings are all one value (the mean-centred profile is the zero vector), a user whose rated movies are all unknown to the active model, or a user whose candidate set is smaller than `limit`. Expected: no NaN scores, no 500, every returned item has a reason, and fewer than `limit` items is allowed. Tests are in Tasks 3.5 and 3.8.
3. **Catalogue/model mismatch.** Expected: a movie missing from the `movies` table is never recommended, and rated, `not_interested` and `thumbs_down` movies are never recommended. Tests are in Tasks 3.5 and 3.10.
4. **Activate or rollback while requests are in flight.** Expected: an in-flight request finishes on the version it started with, the next request uses the new version, the response's `model_version` matches the logged `model_version_id`, and a version that fails to load leaves the old one active. Tests are in Tasks 3.4 and 4.1.
5. **Offline/online scoring drift.** The backend reimplements scoring from artifacts. Expected: for the same user ratings, the backend's top-10 and scores match `ml` M5 within 1e-5. The parity test is in Task 3.4, and CI runs it after the ML smoke job.

---

## Standard task cycle

Every task below follows this cycle. Tasks list only what is specific to them: files, interfaces, the tests with their key assertions, and the commit.

- [ ] Create the branch named in the task, from `dev`.
- [ ] Write the listed tests and run them (`make test-backend`, `make test-frontend`, or `make test-ml`). They must **FAIL** for the expected reason.
- [ ] Implement the listed signatures until the tests pass.
- [ ] Run `make lint && make typecheck && make test`. All must pass.
- [ ] Update `CHANGELOG.md` (if user-visible), `docs/api.md` (if it adds an endpoint) and `frontend/src/api/types.ts` (if a schema changed).
- [ ] Commit with the message given, then open a PR into `dev` using the PR template.

Documentation-only tasks skip the test steps. Their check is listed under **Done when**.

---

# Phase 1: Foundation (finish by 10 Jan 2027, Review 1)

### Task 1.1: Finish the refresh rate-limit fix

**Branch:** `fix/auth-refresh-rate-limit` (current) · **Blocked by:** D5

**Files:**
- Restore: `Makefile` at the repo root (`git checkout HEAD -- Makefile`); delete `scripts/Makefile` (it is a byte-identical copy)
- Already modified: `backend/app/core/rate_limit.py`, `backend/app/api/v1/routers/auth.py`, `backend/app/core/config.py`, `.env.example`, `backend/tests/conftest.py`, `backend/tests/integration/test_auth_rate_limit.py`, `CHANGELOG.md`

**Interfaces (already written):** `limit_credential_requests` (login/register, `auth_rate_limit_per_minute`); `limit_session_requests` (refresh/logout, `auth_session_rate_limit_per_minute = 30`). They count separately: keys are `"credentials:<ip>"` and `"session:<ip>"`.

**Tests that must exist and pass:**
- `test_refresh_does_not_consume_login_budget`: 10 refreshes, then a login → 200.
- `test_session_limit_returns_429_with_retry_after`: request 31 to `/auth/refresh` within one minute → 429, `error.code == "RATE_LIMITED"`, `Retry-After` header present.

**Commit:** `fix(auth): give refresh and logout their own rate limit` → merge into `dev`.

### Task 1.2: ML container and EDA notebook

**Branch:** `feature/eda` (already has `ml/pyproject.toml` and `ml/Dockerfile`)

**Files:**
- Modify: `infra/docker-compose.yml`. Add service `ml` (build `../ml`, `working_dir: /work`, volumes `..:/work:Z`, `profiles: ["ml"]`, port `8888`).
- Modify: `Makefile`. Add `ML := $(COMPOSE) run --rm ml`, plus targets `notebook` (jupyter lab on 0.0.0.0:8888), `eda` (`jupyter nbconvert --to notebook --execute --inplace ml/notebooks/01_eda.ipynb`) and `test-ml` (`$(ML) pytest ml/tests`). Add `test-ml` to `test`.
- Create: `ml/notebooks/01_eda.ipynb`, covering latest-small **and** ML-25M: counts; sparsity; rating-value histogram; ratings per user and per movie (log-log long tail); genre frequencies; ratings per year; median ratings per user. Save figures to `ml/reports/eda/*.png`.
- Create: `docs/evaluation/eda.md`, with findings in prose plus the figures, and the subset filters this suggests for Task 2.3 (with reasons).

**Rule:** the notebook defines no logic that other code imports (§3).

**Done when:** `make eda` runs the notebook clean from a fresh kernel, and `docs/evaluation/eda.md` states the numbers it produced.

**Commit:** `docs(ml): add MovieLens EDA notebook and findings`

### Task 1.3: SRS

**Branch:** `docs/srs`

**Files:** Create `docs/srs/srs.md`, replacing the placeholder README content with a link to it.

**Content:**
- Scope and users (Viewer, Administrator).
- Functional requirements `FR-01…` for every feature in Phases 1–4.
- Non-functional requirements `NFR-01…` taken verbatim from the §1 targets table.
- Use cases UC-01… with actor, preconditions, main flow and alternative flows, plus a use-case diagram (Mermaid).
- A traceability table FR → task ID in this plan.

**Done when:** every FR maps to a task, and every row of §1 maps to an NFR.

**Commit:** `docs(srs): add software requirements specification`

### Task 1.4: Design docs, part 1

**Branch:** `docs/design`

**Files:** `docs/design/architecture.md` (component diagram: browser → nginx → FastAPI → PostgreSQL/registry; `ml` container → registry), `docs/design/erd.md` (all 8 tables from `backend/app/db/models/`, with keys and constraints), `docs/design/dfd.md` (L0 and L1; L2 for "get recommendations"). Diagrams in Mermaid.

**Done when:** the ERD matches `alembic upgrade head` on an empty DB, with every column and constraint present.

**Commit:** `docs(design): add architecture, ERD and DFD`

### Task 1.5: Phase 1 release

**Steps:**
- [ ] CI green on `dev`.
- [ ] Walk through the exit criteria by hand: register → search "toy story" → open the movie → rate it 4.5 → reload and see the rating still there.
- [ ] Tick the Phase 1 boxes in §14 of AGENTS.md.
- [ ] Add a `[0.1.0]` section to `CHANGELOG.md`.
- [ ] PR `dev` → `main`, merge, `git tag v0.1.0`.

**Commit:** `chore(release): 0.1.0 (Phase 1)`

---

# Phase 2: Core ML (11 Jan – 7 Feb 2027, Review 2)

All Phase 2 code lives in `ml/` and runs in the `ml` container. Test fixtures are small **hand-written** CSVs in `ml/tests/fixtures/tiny/` (`ratings.csv` with 6 users × 12 movies, ≈ 50 rows, plus `movies.csv` and `tags.csv`). They are synthetic, not MovieLens data, so committing them is allowed.

### Task 2.1: Configs, CLI skeleton, ML CI job

**Branch:** `feature/ml-skeleton` · **Blocked by:** D1 (`pyyaml`)

**Files:**
- Create: `ml/configs/data.yaml`, `train.yaml`, `eval.yaml`; `ml/src/config.py`; `ml/src/cli.py`; `ml/tests/test_config.py`; `ml/tests/test_surprise_install.py`
- Modify: `ml/pyproject.toml` (add `pyyaml`), `Makefile` (`train`, `eval` replace the `todo` stubs: `$(ML) python -m ml.src.cli train --config $(config)` and `… evaluate --config ml/configs/eval.yaml`), `.github/workflows/ci.yml` (job `ml`: build the image, ruff, mypy, pytest)

**Interfaces (produces):**
```python
@dataclass(frozen=True)
class DataConfig:  dataset: str; raw_dir: Path; processed_dir: Path; min_user_ratings: int
                   min_item_ratings: int; sample_users: int | None; seed: int = 42
@dataclass(frozen=True)
class SplitConfig: test_frac: float = 0.2; val_frac: float = 0.1
@dataclass(frozen=True)
class TrainConfig: data: DataConfig; split: SplitConfig; models: dict[str, dict[str, Any]]
                   registry_dir: Path
@dataclass(frozen=True)
class EvalConfig:  ks: tuple[int, ...] = (5, 10, 20); relevance_threshold: float = 4.0
                   split: Literal["val", "test"] = "val"
def load_train_config(path: Path) -> TrainConfig
def load_eval_config(path: Path) -> EvalConfig
def set_seeds(seed: int) -> None          # random, numpy, and passed to Surprise models
```
`cli.py`: argparse subcommands `train`, `evaluate`, `export`, `experiment`, `worker`. Subcommands not built yet exit with code 2 and the message `"<name>: not implemented yet"`.

**Tests:**
- `test_load_train_config_reads_values`: a temporary YAML gives `seed == 42` and `split.test_frac == 0.2`.
- `test_unknown_key_rejected`: an extra key raises `ValueError`.
- `test_surprise_svd_fits_tiny`: `surprise.SVD(random_state=42)` fits the tiny fixture, and the prediction is a float in [0.5, 5]. This checks the "Surprise 1.1.5 install verified in week 5" item.

**Commit:** `feat(ml): add config loading, CLI skeleton and ML CI job`

### Task 2.2: Ingest

**Branch:** `feature/ml-data`

**Files:** Create `ml/src/ingest.py` and `ml/tests/test_ingest.py`.

**Interfaces:**
```python
@dataclass(frozen=True)
class RawDataset:
    name: str
    ratings: pd.DataFrame   # user_id:int32, movie_id:int32, rating:float32, timestamp:int64
    movies: pd.DataFrame    # movie_id:int32, title:str, genres:list[str]
    tags: pd.DataFrame      # user_id, movie_id, tag:str (lower-cased, stripped), timestamp
def load_movielens(name: Literal["ml-latest-small", "ml-1m", "ml-25m"], raw_dir: Path) -> RawDataset
def dataset_hash(name: str, raw_dir: Path) -> str   # reads <name>.sha256 written by the download script
```
ML-1M reads the `::`-separated `.dat` files and has no tags (empty `tags` frame). `"(no genres listed)"` becomes `[]`.

**Tests:** on the tiny fixture: column dtypes; `genres` split on `|`; `dataset_hash` returns the file's content; a missing dataset raises `FileNotFoundError` naming `make data`.

**Commit:** `feat(ml): load MovieLens datasets into typed frames`

### Task 2.3: Preprocess and documented subset

**Files:** Create `ml/src/preprocess.py` and `ml/tests/test_preprocess.py`. Modify `ml/configs/data.yaml` (25M subset values come from Task 1.2's EDA; the starting point is `min_user_ratings: 20`, `min_item_ratings: 20`, `sample_users` chosen so the subset lands at 1–2M ratings).

**Interfaces:**
```python
@dataclass(frozen=True)
class SubsetReport: n_users: int; n_items: int; n_ratings: int; density: float; filters: dict[str, Any]
def apply_filters(ratings: pd.DataFrame, cfg: DataConfig) -> tuple[pd.DataFrame, SubsetReport]
def save_processed(ratings: pd.DataFrame, report: SubsetReport, out_dir: Path) -> None  # .pkl + report.json
```
Algorithm (must match `docs/evaluation/eda.md` §8 exactly): `users = ratings["user_id"].drop_duplicates()` (file order), then `users.sample(n=sample_users, random_state=seed)`; keep those users' ratings; then repeat the min-ratings filters on users and items until neither removes any rows (k-core). With the chosen config (10,000 / 20 / 20) the report must equal 9,931 users, 6,624 movies, 1,477,996 ratings (`test_ml25m_subset_matches_eda`, `@pytest.mark.slow`, skipped without the data).

**Tests:**
- `test_kcore_is_stable`: after the filters, every user has ≥ `min_user_ratings` and every item has ≥ `min_item_ratings`.
- `test_sampling_deterministic`: same seed gives the same frame; a different seed gives a different set of users.
- `test_report_counts_match_frame`.

**Commit:** `feat(ml): add documented subset filters with report`

### Task 2.4: Per-user temporal split

**Files:** Create `ml/src/split.py` and `ml/tests/test_split.py`.

**Interfaces:**
```python
@dataclass(frozen=True)
class Split:
    train: pd.DataFrame; val: pd.DataFrame; test: pd.DataFrame
    cutoff: pd.Series   # user_id -> timestamp of the user's first val/test rating
def temporal_split(ratings: pd.DataFrame, cfg: SplitConfig) -> Split
```
Rule: sort each user's ratings by `(timestamp, movie_id)`. Test = the last `ceil(0.2·n)`. Validation = the last `ceil(0.1·n_rest)` of what remains. Train = the rest. A user with fewer than 3 ratings goes entirely to train.

**Tests:**
- `test_no_future_leakage`: for every user, `max(train.timestamp) <= min(val.timestamp) <= min(test.timestamp)`.
- `test_fractions`: a user with 10 ratings → 2 test, 1 validation, 7 train.
- `test_disjoint_and_complete`: the union of the three equals the input, with no row in two parts.
- `test_ties_broken_by_movie_id`: two ratings with the same timestamp split deterministically.

**Commit:** `feat(ml): add per-user temporal train/val/test split`

### Task 2.5: Metrics

**Files:** Create `ml/src/metrics.py` and `ml/tests/test_metrics.py`.

**Interfaces:**
```python
def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float
def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float
def precision_at_k(ranked: Sequence[int], relevant: set[int], k: int) -> float   # denominator is always k
def recall_at_k(ranked: Sequence[int], relevant: set[int], k: int) -> float      # caller skips users with no relevant items
def ndcg_at_k(ranked: Sequence[int], relevant: set[int], k: int) -> float         # binary gain, log2(rank+1)
def catalogue_coverage(rec_lists: Iterable[Sequence[int]], n_items: int) -> float
def intra_list_diversity(rec: Sequence[int], item_vectors: sp.csr_matrix, index: Mapping[int, int]) -> float  # mean pairwise (1 - cosine)
def novelty(rec: Sequence[int], item_pop: Mapping[int, int], n_users: int) -> float  # mean -log2(pop/n_users)
```

**Tests (hand-computed):**
```python
assert rmse(np.array([4, 3]), np.array([3, 5])) == pytest.approx(1.58114, abs=1e-5)
assert mae(np.array([4, 3]), np.array([3, 5])) == 1.5
r, rel = [1, 2, 3, 4, 5], {1, 3}
assert precision_at_k(r, rel, 5) == 0.4 and precision_at_k(r, rel, 2) == 0.5
assert recall_at_k(r, rel, 5) == 1.0 and recall_at_k(r, rel, 2) == 0.5
assert ndcg_at_k(r, rel, 5) == pytest.approx(1.5 / (1 + 1 / math.log2(3)), abs=1e-5)  # 0.91972
assert precision_at_k([1, 2], {1}, 5) == 0.2            # short list still divides by k
assert catalogue_coverage([[1, 2], [2, 3]], 10) == 0.3
assert novelty([1, 2], {1: 50, 2: 25}, 100) == 1.5
# intra_list_diversity: two orthogonal unit vectors -> 1.0; two identical -> 0.0; a single item -> 0.0
```

**Commit:** `feat(ml): add rating, ranking and beyond-accuracy metrics`

### Task 2.6: Recommender interface

**Files:** Create `ml/src/models/__init__.py`, `ml/src/models/base.py` and `ml/tests/models/test_base.py`.

**Interfaces (every model uses these):**
```python
@dataclass(frozen=True)
class ItemIndex:                      # movie_id <-> column; built from TRAIN items only
    ids: np.ndarray                   # int32, sorted
    def col(self, movie_id: int) -> int | None
@dataclass(frozen=True)
class UserProfile:                    # what a model knows about one user; the same shape is used online
    user_id: int | None               # None = not seen in training (app user, cold-start experiment)
    movie_ids: np.ndarray             # int32
    ratings: np.ndarray               # float32, same length
@dataclass(frozen=True)
class Evidence: movie_id: int | None; term: str | None; weight: float
@dataclass(frozen=True)
class Reason: type: Literal["content", "collaborative", "popular"]; text: str; evidence: list[Evidence]
class Recommender(ABC):
    def fit(self, train: pd.DataFrame, items: ItemIndex, movies: pd.DataFrame) -> Self
    def predict(self, user: UserProfile, movie_ids: np.ndarray) -> np.ndarray          # ratings, float32
    def score_all(self, user: UserProfile) -> np.ndarray                               # one score per ItemIndex column; NaN never allowed
    def recommend(self, user: UserProfile, k: int, exclude: set[int] = frozenset()) -> list[tuple[int, float]]
    def explain(self, user: UserProfile, movie_id: int) -> Reason
```
`recommend` has a concrete default: `score_all`, mask the user's rated movies and `exclude` to `-inf`, take the top k via `np.argpartition`, sort by `(-score, movie_id)`. Methods a model does not support raise `NotImplementedError` (see the §7.3 table).

**Tests:** a stub subclass with fixed `score_all` checks that `recommend` excludes rated and `exclude` items, returns k items sorted, breaks ties by `movie_id`, and returns fewer than k when there are fewer candidates.

**Commit:** `feat(ml): add Recommender interface and shared types`

### Task 2.7: M0 bias baseline, M1 popularity

**Files:** Create `ml/src/models/baselines.py` and `ml/tests/models/test_baselines.py`.

**Interfaces:**
```python
class BiasBaseline(Recommender):      # M0: fit, predict (score_all = predict for every item)
    def __init__(self, reg_user: float = 10.0, reg_item: float = 25.0, n_iter: int = 10) -> None
    mu: float; bu: dict[int, float]; bi: np.ndarray   # bi is indexed by ItemIndex column
    def user_bias(self, user: UserProfile) -> float   # known user: learned; unknown user: regularised mean residual
class Popularity(Recommender):        # M1: fit, recommend
    def __init__(self, min_votes_quantile: float = 0.8) -> None
    def recommend_for_genres(self, genres: Sequence[str], k: int, exclude: set[int]) -> list[tuple[int, float]]
```
M0 uses alternating regularised updates: `bi = Σ(r − μ − bu)/(reg_item + n_i)`, then `bu` the same way. M1 uses the weighted rating `WR = v/(v+m)·R + m/(v+m)·C`, with `m` = the `min_votes_quantile` of vote counts, computed on train.

**Tests:**
- `test_m0_global_mean`: `mu` equals the train mean.
- `test_m0_item_bias_sign`: an item rated 5 by everyone has `bi > 0`.
- `test_m0_unknown_user`: an unknown user with no ratings gets `mu + bi`.
- `test_m1_order`: a 5.0 movie with 1 vote ranks below a 4.5 movie with 100 votes.
- `test_m1_genres`: `recommend_for_genres(["Comedy"])` returns only comedies, excluding `exclude`.
- Both models are deterministic.

**Commit:** `feat(ml): add M0 bias baseline and M1 popularity`

### Task 2.8: M2 content model (TF-IDF)

**Files:** Create `ml/src/features.py`, `ml/src/models/content.py`, `ml/tests/test_features.py` and `ml/tests/models/test_content.py`.

**Interfaces:**
```python
def build_item_documents(movies: pd.DataFrame, tags: pd.DataFrame, cutoff: pd.Series) -> pd.Series
    # movie_id -> "genre_scifi genre_action <tag tokens>"; a tag row counts only if timestamp < cutoff[user_id]
def fit_tfidf(docs: pd.Series, items: ItemIndex, min_df: int = 2, max_features: int = 20000)
    -> tuple[TfidfVectorizer, sp.csr_matrix]        # rows aligned to ItemIndex, L2-normalised, float32
class ContentRecommender(Recommender):              # M2: all four methods
    def __init__(self, k_neighbours: int = 30, shrink: float = 10.0) -> None
```
Scoring is the same for prediction and ranking (Task 3.1 depends on this):
```text
sim(i, j)  = x_i · x_j                       (cosine; rows are L2-normalised)
N_k(i)     = top-k rated items j by sim(i, j), sim > 0
pred(u, i) = r̄_u + Σ_{j∈N_k(i)} sim(i,j)(r_uj − r̄_u) / (Σ_{j∈N_k(i)} sim(i,j) + shrink)
score_all  = clip(pred, 0.5, 5.0)            (a user with no ratings: NaN-free → global mean)
explain    = j* = argmax_j sim(i,j)·r_uj over the user's ratings ≥ 4.0 (else over all of the user's ratings);
             terms = top 3 of (x_i ⊙ x_j*) by weight; text "Because you liked {j*} — shares {terms}"
```

**Tests:**
- `test_vocab_fit_on_train_items_only`: a term that appears only on a movie outside `ItemIndex` is not in the vocabulary.
- `test_tag_after_cutoff_ignored`.
- `test_rows_l2_normalised_float32`.
- `test_similar_genre_ranked_higher`: a user who rated two sci-fi films 5 gets a sci-fi film above a romance.
- `test_constant_ratings_no_nan`: a user who rated everything 3.0 gets a finite `score_all`.
- `test_explain_names_top_contributor`: `evidence[0].movie_id` is the rated movie with the largest `sim·r`, and the terms are a non-empty subset of both documents' terms.

**Commit:** `feat(ml): add M2 TF-IDF content model with explanations`

### Task 2.9: M3 item-KNN

**Files:** Create `ml/src/models/item_knn.py` and `ml/tests/models/test_item_knn.py`. **Blocked by:** D3 (then amend `docs/adr/0003-surprise-for-collaborative-models.md`).

**Interfaces:**
```python
class ItemKNN(Recommender):          # M3: all four methods; uses a fitted BiasBaseline
    def __init__(self, k: int = 50, shrinkage: float = 100.0, min_support: int = 3, block_size: int = 1000) -> None
    neighbours: np.ndarray           # int32 [n_items, k], column indices, -1 = padding
    sims: np.ndarray                 # float32 [n_items, k]
```
```text
Fit:   X = train residuals r_ui − (μ + b_u + b_i) as csr (users × items, float32)
       for each block of items: S = Xᵀ_block X (sparse), co-support counts n_ij from the binary matrix
       sim = S_ij / (‖x_i‖‖x_j‖) · n_ij / (n_ij + shrinkage); drop n_ij < min_support and self; keep top-k per row
Score: pred(u,i) = b_ui + Σ_{j∈N_k(i)∩I_u} sim(i,j)(r_uj − b_uj) / Σ |sim(i,j)|   (empty set → b_ui)
Explain: j* = argmax over N_k(i)∩I_u of sim(i,j)·r_uj; text "Because you rated {j*} {r}★ — people who liked it also liked this"
```

**Tests:**
- `test_neighbours_symmetric_signal`: two items co-rated identically by all users are each other's top neighbour.
- `test_no_dense_item_matrix`: peak `S` memory stays per block (assert that `block_size` controls the array shape).
- `test_float32_storage`.
- `test_falls_back_to_baseline_without_overlap`.
- `test_rmse_close_to_surprise` (latest-small; marked `@pytest.mark.slow`, skipped when the data is missing): RMSE within 0.02 of `surprise.KNNBaseline(k=50, sim_options={"name": "pearson_baseline", "user_based": False})` on the same split.
- `test_explain_returns_a_rated_neighbour`.

**Commit:** `feat(ml): add sparse top-k item-KNN (M3) with explanations`

### Task 2.10: M4 SVD with fold-in

**Files:** Create `ml/src/models/svd.py` and `ml/tests/models/test_svd.py`.

**Interfaces:**
```python
@dataclass(frozen=True)
class SvdFactors: mu: float; bi: np.ndarray; qi: np.ndarray; item_ids: np.ndarray; reg: float   # float32
class SvdRecommender(Recommender):   # M4: fit, predict, score_all, recommend
    def __init__(self, n_factors: int = 100, n_epochs: int = 20, lr_all: float = 0.005,
                 reg_all: float = 0.02, seed: int = 42) -> None
    def factors(self) -> SvdFactors
def fold_in(f: SvdFactors, cols: np.ndarray, ratings: np.ndarray) -> tuple[float, np.ndarray]   # (b_u, p_u)
```
```text
fold_in: b_u = Σ(r − μ − b_i) / (n + 10.0)
         p_u = (Q_Iᵀ Q_I + f.reg·n·I)⁻¹ Q_Iᵀ (r − μ − b_i − b_u)        (n = number of the user's rated items known to the model)
pred   = μ + b_u + b_i + q_i·p_u, clipped to [0.5, 5]
Known training users use Surprise's learned b_u, p_u; unknown users (user_id None) use fold_in.
```

**Tests:**
- `test_deterministic_with_seed`.
- `test_fold_in_tracks_trained_user`: on latest-small, for 20 training users, the Pearson correlation between fold-in predictions and trained predictions on held-out items is > 0.8.
- `test_unknown_item_gets_baseline` (`μ + b_u`).
- `test_factors_float32`.

**Commit:** `feat(ml): add SVD (M4) with fold-in for unseen users`

### Task 2.11: Evaluation runner

**Files:** Create `ml/src/evaluate.py` and `ml/tests/test_evaluate.py`. Modify `ml/src/cli.py` (`evaluate`).

**Interfaces:**
```python
@dataclass
class ModelReport:
    model: str; split: str; metrics: dict[str, float]          # "rmse", "ndcg@10", "coverage", …
    per_user: pd.DataFrame                                     # user_id × metric, kept for stats in Phase 4
    n_users_ranked: int; n_users_skipped_no_relevant: int
def evaluate_model(model: Recommender, name: str, split: Split, target: Literal["val", "test"],
                   items: ItemIndex, movies: pd.DataFrame, cfg: EvalConfig) -> ModelReport
def write_report(reports: list[ModelReport], out_dir: Path, tag: str) -> None   # <tag>.csv, <tag>.md, per_user/<model>.pkl
def guard_test_split(reports_dir: Path, final: bool) -> None
```
Protocol: a user's profile for evaluation is their **train** ratings (validation runs) or train + val (the final test run). Candidates are all `ItemIndex` items the user has not rated. Relevant items are target-split ratings ≥ 4.0. Rating metrics cover target pairs whose item is in `ItemIndex`. Models without `predict` (M1) report RMSE/MAE as empty, never 0. `guard_test_split` raises unless `final=True`. It writes `ml/reports/.test_used` containing the timestamp and git commit, and refuses a second run if the file exists (§7.2 "test set used once").

**Tests:**
- `test_ranks_against_all_unrated`: on the tiny fixture with a stub model, the candidate count equals `n_items − n_rated`.
- `test_users_without_relevant_items_skipped_and_counted`.
- `test_m1_has_no_rmse`.
- `test_test_split_refused_without_final`.
- `test_test_split_refused_second_time`.
- `test_report_has_every_7_4_metric`: P/R/NDCG@{5,10,20}, RMSE, MAE, coverage, diversity, novelty.

**Commit:** `feat(ml): add evaluation runner with test-set guard`

### Task 2.12: Model registry and `make train`

**Files:** Create `ml/src/registry.py`, `ml/src/train.py` and `ml/tests/test_registry.py`. Modify `ml/src/cli.py` (`train`) and `Makefile` (pass `GIT_COMMIT=$(git rev-parse HEAD)` into the container). **Blocked by:** D2.

**Interfaces:**
```python
REQUIRED_MANIFEST_KEYS = ("version", "created_at", "git_commit", "dataset_name", "dataset_hash", "split",
                          "seed", "hyperparameters", "metrics", "python_version", "library_versions", "is_active")
def next_version(registry_dir: Path) -> str                      # "v001", "v002", …
def validate_manifest(manifest: Mapping[str, Any]) -> list[str]  # list of problems; empty = valid
def write_version(registry_dir: Path, artifacts: Mapping[str, Any], hybrid: Mapping[str, float] | None,
                  manifest: Mapping[str, Any]) -> Path           # writes to a temp dir, then renames (atomic)
def run_training(cfg: TrainConfig) -> Path                       # ingest → filter → split → fit → evaluate(val) → write
```
Artifact layout (with D2 approved):
```text
content.joblib  {"item_ids": int32[n], "matrix": csr float32 [n, V], "terms": list[str], "k_neighbours", "shrink"}
item_knn.joblib {"item_ids", "neighbours": int32[n,k], "sims": float32[n,k], "mu", "bi": float32[n]}
svd.joblib      SvdFactors as a dict of arrays
hybrid.json     {"alpha_max", "alpha_min", "lambda", "collab_knn_weight", "prior_weight"}  # prior_weight = M1's m
popular.joblib  {"overall": int32[200], "by_genre": {genre: int32[100]}, "counts": {movie_id: int}, "n_users"}
```
`manifest.metrics` holds the validation `ModelReport.metrics` for every model, keyed by model ID (`M0` … `M5`). `is_active` is always `false` when written.

**Tests:**
- `test_versions_increment`.
- `test_manifest_complete` (`validate_manifest(...) == []`).
- `test_missing_key_reported`.
- `test_partial_write_leaves_no_version_dir`: an exception mid-write leaves no `vNNN/`.
- `test_train_smoke_tiny`: `run_training` on the tiny fixture produces all 5 files plus the manifest.

**Commit:** `feat(ml): add versioned model registry and make train`

### Task 2.13: First results (M0–M4), Phase 2 release

**Steps:**
- [ ] `make data` (small, 1m, 25m), then `make train config=ml/configs/train.yaml` on latest-small and on the 25M subset.
- [ ] `make eval` → `ml/reports/phase2_val_<dataset>.{csv,md}`.
- [ ] Write `docs/evaluation/phase2-results.md`: the subset report, a validation table for M0–M4, and an honest note for any model that does not beat M0/M1 (§7.4).
- [ ] CI job `ml-smoke`: download latest-small (cached by SHA), run `train` and `evaluate` on validation, upload the registry dir as a CI artifact for Task 3.4's parity test.
- [ ] Amend ADR 0003 (D3). Tick Phase 2 in §14. PR `dev` → `main`, tag `v0.2.0`.

**Done when:** a second `make train` on the same commit produces identical metrics (reproducible), and the manifest is complete.

**Commit:** `docs(evaluation): add Phase 2 validation results for M0–M4`

---

# Phase 3: Intelligence (8 Feb – 7 Mar 2027, Review 3)

### Task 3.1: M5 adaptive hybrid and tuning

**Files:** Create `ml/src/models/hybrid.py`, `ml/src/tune.py` and `ml/tests/models/test_hybrid.py`. Modify `ml/configs/train.yaml` (tuning grid) and `ml/src/train.py` (fit and save M5; also write `parity_users.json` into the version dir: 5 validation users' profiles with M5's top-10 IDs and scores, used by Task 3.4).

**Interfaces:**
```python
def alpha(n_u: int | np.ndarray, alpha_min: float, alpha_max: float, lam: float) -> float | np.ndarray
def normalise(r: np.ndarray) -> np.ndarray          # (r − 0.5) / 4.5, clipped to [0, 1]
@dataclass(frozen=True)
class HybridParams: alpha_min: float; alpha_max: float; lam: float; collab_knn_weight: float
class HybridRecommender(Recommender):                # M5: all four methods
    def __init__(self, content: ContentRecommender, knn: ItemKNN, svd: SvdRecommender,
                 popularity: Popularity, params: HybridParams) -> None
def tune_hybrid(models: ..., split: Split, grid: Mapping[str, Sequence[float]]) -> HybridParams  # maximise val NDCG@10
```
```text
C = normalise(content.score_all(u))
R = normalise(w·knn.score_all(u) + (1 − w)·svd.score_all(u))        w = collab_knn_weight
S = α(n_u)·C + (1 − α(n_u))·R ;   predict = 0.5 + 4.5·S
n_u = 0 → recommend() delegates to popularity.recommend_for_genres(user's genres)
Grid: alpha_max ∈ {0.6, 0.7, 0.8, 0.9, 1.0}, alpha_min ∈ {0.0, 0.1, 0.2, 0.3}, lam ∈ {0.01, 0.05, 0.1, 0.2, 0.5}, w ∈ {0, 0.25, 0.5, 0.75, 1}
Explain: contribution_c = α·C_i, contribution_r = (1 − α)·R_i.
         If contribution_c ≥ contribution_r, or the item has no KNN evidence → content.explain;
         otherwise → knn.explain. If the chosen explainer has no evidence → the other; if neither → "popular".
```

**Tests:**
- `test_alpha_schedule`: `alpha(0) == alpha_max`, the function is monotonically decreasing, and `alpha(10**6) ≈ alpha_min`.
- `test_blend_formula`: with fixed stub scores, `S` equals the hand-computed value.
- `test_scores_in_unit_interval`.
- `test_zero_ratings_uses_genre_popularity`.
- `test_every_recommendation_has_reason_with_evidence`: 100% of `recommend(k=20)` outputs for 5 fixture users have a reason. Content and collaborative reasons have non-empty `evidence`; popular reasons name a genre.
- `test_tuning_never_touches_test` (`tune_hybrid` receives only `train` and `val`).

**Commit:** `feat(ml): add adaptive hybrid M5 with validation tuning`

### Task 3.2: Cold-start curve and weight sweep

**Files:** Create `ml/src/experiments.py` and `ml/tests/test_experiments.py`. Modify `cli.py` (`experiment cold-start|weight-sweep`) and `Makefile` (`experiments`).

**Interfaces:**
```python
REVEALED = (1, 3, 5, 10, 20, 50)
def cold_start_curve(models: Mapping[str, Recommender], split: Split, ..., target: str = "val") -> pd.DataFrame
    # users with ≥ 50 train ratings; profile = the user's first n train ratings (chronological), user_id=None
    # → NDCG@10, RMSE per (model, n). Models: M1, M2, M3, M4 (fold-in), M5
def weight_sweep(hybrid: HybridRecommender, split: Split, ...) -> pd.DataFrame
    # fixed α ∈ {0.0, 0.1, …, 1.0} plus "adaptive" → NDCG@10, RMSE
```
Outputs: `ml/reports/cold_start_val.{csv,png}` and `ml/reports/weight_sweep_val.{csv,png}` (matplotlib, Agg).

**Tests:**
- `test_profiles_truncated_chronologically`.
- `test_unknown_user_path_used` (`user_id is None` for every profile).
- `test_sweep_has_12_rows_per_metric` (11 fixed values plus adaptive).

**Commit:** `feat(ml): add cold-start curve and hybrid weight sweep experiments`

### Task 3.3: K-Means mood clusters and new artifacts

**Files:** Create `ml/src/models/clustering.py` and `ml/tests/models/test_clustering.py`. Modify `ml/src/train.py` and `registry.py` (`clusters.joblib`). **Blocked by:** D2.

**Interfaces:**
```python
@dataclass(frozen=True)
class MoodClusters: item_ids: np.ndarray; labels: np.ndarray; names: list[str]; top_terms: list[list[str]]
def fit_mood_clusters(tfidf: sp.csr_matrix, terms: list[str], items: ItemIndex,
                      k: int = 12, svd_dims: int = 64, seed: int = 42) -> MoodClusters
```
Method: `TruncatedSVD(svd_dims)`, then L2-normalise, then `KMeans(k, n_init=10, random_state=seed)`. The name of each cluster is its top 3 TF-IDF terms, taken from the mean of the cluster's rows. The cluster sizes and names are written to `docs/evaluation/` so a human can check they make sense.

**Tests:** deterministic labels; every item gets a label; every cluster is non-empty; `names` has length k.

**Commit:** `feat(ml): add K-Means mood clusters artifact`

### Task 3.4: Backend model loader and hot-swap holder

**Branch:** `feature/recommender-serving` · **Blocked by:** D1 (numpy, scipy, joblib), D7

**Files:**
- Create: `backend/app/recommender/__init__.py`, `loader.py`, `holder.py`; `backend/tests/fixtures/registry_builder.py` (**code** that writes a tiny synthetic registry into `tmp_path`, so no model files are committed); `backend/tests/unit/test_loader.py`; `backend/tests/integration/test_parity.py`
- Modify: `backend/pyproject.toml`, `backend/app/main.py` (FastAPI `lifespan`: read the active version from the DB through `ModelVersionService`, then `holder.load_active(...)`), `backend/app/core/errors.py` (`ModelUnavailableError`, 503, `MODEL_UNAVAILABLE`; `InvalidModelError`, 400, `INVALID_MODEL_VERSION`)
- Create: `backend/app/repositories/model_version.py`, `backend/app/services/model_version.py`

**Interfaces:**
```python
@dataclass(frozen=True)
class LoadedModel:
    version: str; version_id: int
    item_ids: np.ndarray; col: dict[int, int]                      # ml_movie_id -> column
    content: ContentArtifact; knn: KnnArtifact; svd: SvdArtifact
    hybrid: HybridParams; popular: PopularArtifact; clusters: ClusterArtifact | None
def load_version(path: Path, version_id: int) -> LoadedModel     # validates manifest + shapes; raises InvalidModelError
class ModelHolder:
    def get(self) -> LoadedModel | None
    def swap(self, model: LoadedModel) -> None                   # one reference assignment under a lock
model_holder = ModelHolder()                                     # module singleton; get_model() dependency in deps.py
class ModelVersionRepository: get_active(); get_by_version(v); list_all(); set_active(id)
class ModelVersionService:     active_model_path() -> tuple[int, Path] | None
```
`ContentArtifact`, `KnnArtifact`, `SvdArtifact`, `PopularArtifact`, `ClusterArtifact` and the backend's own `HybridParams` are frozen dataclasses in `loader.py` that mirror the Task 2.12 artifact layout; the backend never imports `ml`. Requests call `holder.get()` **once** and use that object for the whole request (Review Focus 4).

**Tests:**
- `test_load_valid_registry`.
- `test_manifest_missing_key_raises_invalid_model`.
- `test_shape_mismatch_raises` (`item_ids` length ≠ matrix rows).
- `test_startup_without_active_model_serves_health` (the app starts; `/health` reports `model: null`).
- `test_swap_does_not_affect_reference_already_taken`.
- `test_parity_with_ml` (skipped unless `CINEMATCH_PARITY_REGISTRY` is set; CI sets it to the `ml-smoke` artifact): for the 5 users in the artifact's `parity_users.json` (written by Task 3.1's `run_training`), the backend's top-10 IDs are equal to ml M5's and the scores match within 1e-5.

**Commit:** `feat(recommender): load registry artifacts at startup with hot-swap holder`

### Task 3.5: Serving engine

**Files:** Create `backend/app/recommender/engine.py` and `backend/tests/unit/test_engine.py`.

**Interfaces:**
```python
@dataclass(frozen=True)
class UserSignals:                      # built by the service; ml ids only
    rated: dict[int, float]             # ml_movie_id -> rating (plus feedback pseudo-ratings)
    excluded: set[int]                  # not_interested, thumbs_down, rated
    genres: list[str]
@dataclass(frozen=True)
class Scored:                           # parallel arrays over the candidate columns
    cols: np.ndarray; final: np.ndarray; content: np.ndarray; collab: np.ndarray; alpha: float
def score(model: LoadedModel, signals: UserSignals) -> Scored
def top_n(model: LoadedModel, scored: Scored, n: int, allowed: set[int] | None,
          mood: int | None = None, discovery: float = 0.0) -> list[tuple[int, float]]   # (ml_movie_id, score)
def popular_for(model: LoadedModel, genres: list[str], n: int, excluded: set[int], allowed: set[int] | None) -> list[int]
```
The math is identical to Task 3.1. Rated movies unknown to the model are ignored when scoring but stay in `excluded`. Top-N uses `heapq.nlargest(n, …, key=(score, -id))` over the masked candidates (§3: "rank (heap)"). `allowed` = the catalogue's `ml_movie_id`s (Review Focus 3). Discovery re-rank: `S' = (1 − d)·S + d·nov_norm`, where `nov = −log2(count/n_users)`, min–max scaled over candidates, and `d ∈ [0, 1]`. A mood restricts candidates to that cluster's items.

**Tests:**
- `test_blend_matches_formula`.
- `test_rated_and_excluded_never_returned`.
- `test_items_outside_allowed_never_returned`.
- `test_unknown_rated_movies_ignored_not_crash`.
- `test_constant_ratings_no_nan`.
- `test_fewer_candidates_than_n`.
- `test_ties_broken_by_movie_id`.
- `test_zero_ratings_returns_genre_popular`.
- `test_discovery_1_prefers_low_popularity`.
- `test_mood_filters_cluster`.

**Commit:** `feat(recommender): add blend, heap top-N and discovery re-rank`

### Task 3.6: Serving explanations

**Files:** Create `backend/app/recommender/explain.py` and `backend/tests/unit/test_explain.py`.

**Interfaces:**
```python
@dataclass(frozen=True)
class ServedReason: type: Literal["content", "collaborative", "popular"]; text: str; evidence: list[dict[str, Any]]
def explain(model: LoadedModel, signals: UserSignals, scored: Scored, ml_movie_id: int,
            titles: Mapping[int, str]) -> ServedReason
```
Selection rules, evidence and wording are as in Task 3.1. Evidence items are `{"movie_id": <db id>, "title", "rating"}` or `{"term"}`, and the service maps ml ids to DB ids. Popular reason text is `"Popular in {genre}, a genre you picked"`, where the genre is the first of the user's picked genres that the movie has.

**Tests:**
- `test_content_reason_names_highest_contributing_rated_movie`.
- `test_collaborative_reason_names_neighbour`.
- `test_popular_reason_names_picked_genre`.
- `test_reason_present_for_every_item` (loop over `top_n(20)`).
- `test_no_reason_without_evidence_except_popular`.

**Commit:** `feat(recommender): build reasons from real model signals`

### Task 3.7: Recommendation service and `GET /recommendations`

**Files:**
- Create: `backend/app/schemas/recommendation.py`, `backend/app/services/recommendation.py`, `backend/app/repositories/recommendation_log.py`, `backend/app/repositories/feedback.py` (read side), `backend/app/api/v1/routers/recommendations.py`
- Tests: `backend/tests/unit/test_recommendation_service.py` (repositories mocked), `backend/tests/integration/test_recommendations_api.py`
- Modify: `main.py`, `deps.py`, `docs/api.md`, `frontend/src/api/types.ts`

**Interfaces:**
```python
class ReasonOut(BaseModel): type: Literal["content", "collaborative", "popular"]; text: str; evidence: list[dict[str, Any]]
class RecommendationItem(BaseModel): movie: MovieSummary; score: float; reason: ReasonOut
class RecommendationList(BaseModel): model_version: str; items: list[RecommendationItem]
class RecommendationService:
    def __init__(self, db: Session, model: LoadedModel | None, ...) -> None
    def for_user(self, user: User, limit: int, mood: int | None, discovery: float) -> RecommendationList
# GET /api/v1/recommendations?limit=10&mood=<int>&discovery=0.0   (limit 1–50, discovery 0–1)
```
The service loads ratings and feedback, maps DB ↔ ml ids through `movies.ml_movie_id`, calls the engine and explain, writes one `recommendation_logs` row (`items`, `latency_ms` measured with `time.perf_counter`, `model_version_id`), commits, and returns the list. With no model loaded it raises `ModelUnavailableError` (503).

**Tests:**
- Success → 200; every item has a `reason`; `model_version` matches the log row.
- No token → 401.
- `limit=0` or `discovery=2` → 422.
- No active model → 503 `MODEL_UNAVAILABLE`.
- Rated movies absent from the response.
- A user whose only ratings are on movies unknown to the model → 200 with popular reasons (Review Focus 2).
- One log row per call.

**Commit:** `feat(recommendations): add GET /recommendations with reasons and logging`

### Task 3.8: Cold-start onboarding end to end

**Files:**
- Backend: `PUT /api/v1/users/me/preferences` (`{genres: list[str]}`, at least 3 genres, each in `list_genres`), and `GET /api/v1/movies/onboarding?genres=a,b,c&limit=12` (popular-by-genre seeds from `popular_for`, excluding already-rated movies) → modify `routers/users.py`, `routers/movies.py`, `services/user.py` (create), `schemas/user.py`
- Modify `Makefile` `seed`: accept `dataset=` (default `ml-latest-small`; production uses `ml-25m`, per D6)
- Frontend: create `src/features/onboarding/OnboardingPage.tsx`, `GenrePicker.tsx`, `src/api/onboarding.ts`; modify `routes.tsx` (signed-in users with fewer than 3 `preferred_genres` are redirected to `/onboarding`)
- Tests: `backend/tests/integration/test_onboarding_api.py`, `frontend/src/__tests__/OnboardingPage.test.tsx`

**Tests:**
- 2 genres → 422; an unknown genre → 400 `UNKNOWN_GENRE`; 3 valid genres → 200 and `preferred_genres` saved.
- The seeds contain only movies in the picked genres.
- Frontend: the Continue button stays disabled until 3 genres are picked; rating a seed calls `PUT /ratings/{id}`; Finish navigates to `/`.
- A user with 0 ratings then gets reasons of type `popular` from `/recommendations`.

**Commit:** `feat(onboarding): add genre picks and seed ratings flow`

### Task 3.9: Recommendations UI

**Files:** Create `src/features/recommendations/RecommendationsPage.tsx`, `ReasonBadge.tsx` and `src/api/recommendations.ts` (`useRecommendations({limit, mood, discovery})`). Modify `routes.tsx` (`/` = recommendations once onboarded) and `MovieCard.tsx` (optional `reason` slot). Test: `frontend/src/__tests__/RecommendationsPage.test.tsx`.

**Tests:**
- The list renders each reason's text.
- "Why?" toggles the evidence list and is keyboard operable (Enter/Space), with `aria-expanded`.
- A 503 shows "Recommendations are not available yet".
- Loading and empty states.

**Commit:** `feat(frontend): show explained recommendations`

### Task 3.10: Feedback and live re-ranking

**Files:**
- Backend: `schemas/feedback.py`, `repositories/feedback.py` (add the write side), `services/feedback.py`, `routers/feedback.py` (`POST /api/v1/feedback` → 201 `{id, movie_id, kind, created_at}`), `recommender/session_feedback.py`
- Frontend: thumbs up, thumbs down and "Not interested" buttons in `ReasonBadge`/card; a mutation in `src/api/feedback.ts` that invalidates `["recommendations"]`
- Tests: `backend/tests/unit/test_session_feedback.py`, `backend/tests/integration/test_feedback_api.py`, `frontend/src/__tests__/Feedback.test.tsx`

**Interfaces:**
```python
THUMBS_UP_PSEUDO = 4.5; THUMBS_DOWN_PSEUDO = 1.5
def apply_feedback(signals: UserSignals, events: Sequence[tuple[int, str]]) -> UserSignals
    # latest event per movie wins; thumbs_up → pseudo-rating 4.5 unless already rated;
    # thumbs_down → pseudo 1.5 and excluded; not_interested → excluded only
```

**Tests:**
- `test_thumbs_up_moves_similar_items_up` (synthetic artifacts: an item whose only neighbour is X ranks higher after a thumbs-up on X).
- `test_not_interested_never_returned` (Review Focus 3).
- `test_explicit_rating_beats_pseudo`.
- API: 201, 401, and 422 for a bad `kind`.
- Frontend: clicking "Not interested" removes the card after the refetch.

**Commit:** `feat(feedback): thumbs and not-interested re-rank recommendations live`

### Task 3.11: Watchlist

**Files:** `schemas/watchlist.py`, `repositories/watchlist.py`, `services/watchlist.py`, `routers/watchlist.py`; frontend `src/features/watchlist/WatchlistPage.tsx`, `src/api/watchlist.ts`, and a toggle button on `MoviePage`; tests for both sides.

**API:** `GET /api/v1/watchlist?page&page_size` → `Page[WatchlistEntry{movie, added_at}]`; `PUT /api/v1/watchlist/{movie_id}` → 201 when added, 200 when already present; `DELETE /api/v1/watchlist/{movie_id}` → 204, or 404 if the movie is not on the list. The watchlist has no effect on recommendations.

**Tests:** success; 401; 404 for an unknown movie; a second PUT is idempotent (one row); frontend toggle state.

**Commit:** `feat(watchlist): add watchlist API and page`

### Task 3.12: Similar movies

**Files:** `recommender/engine.py` (add `similar(model, ml_movie_id, n, allowed) -> list[tuple[int, float, str]]`, which uses KNN neighbours first and fills from content cosine, with a source tag per item); `services/recommendation.py`; `routers/movies.py` (`GET /api/v1/movies/{id}/similar?limit=10`, public, `{items: [{movie, score, reason}]}`); a "More like this" row on `MoviePage`.

**Tests:** never returns the movie itself; returns at most `limit` items; an unknown movie → 404; no model → 503; a movie unknown to the model → 200 with empty `items`.

**Commit:** `feat(movies): add similar-movies row`

### Task 3.13: Moods and discovery slider

**Files:** Backend `GET /api/v1/moods` → `[{id, name, top_terms}]` (from `clusters`), plus the `mood`/`discovery` params already on `/recommendations` (Task 3.7). Frontend: `MoodChips.tsx` and `DiscoverySlider.tsx` (a labelled `<input type=range>` from 0 to 1 in steps of 0.1, debounced through `useDebouncedCallback`) on `RecommendationsPage`.

**Tests:** `/moods` → 200 and a list of length k; an unknown mood id → 400 `UNKNOWN_MOOD`; the slider is keyboard accessible and changing it refetches with `discovery`.

**Commit:** `feat(recommendations): add mood clusters and discovery slider`

### Task 3.14: Phase 3 release

**Steps:**
- [ ] Hybrid validation results, cold-start curve and weight sweep in `docs/evaluation/phase3-results.md`. State honestly whether the hybrid beats the collaborative models at ≤ 5 ratings.
- [ ] Sequence diagrams (get recommendations, feedback re-rank) and an activity diagram (onboarding) in `docs/design/`. Update ADR 0004 with the tuned values.
- [ ] Update `docs/api.md` with every new endpoint.
- [ ] Exit criteria: explained recommendations live in the UI, and the hybrid evaluated on validation.
- [ ] Tick Phase 3 in §14. PR → `main`, tag `v0.3.0`.

---

# Phase 4: Admin, Quality and Release (8 Mar – 4 Apr 2027, Final)

### Task 4.1: Admin model management (sync, activate, rollback)

**Blocked by:** D4

**Files:**
- Migration `make migration m="add activated_at to model_versions"` (hand-reviewed, with a downgrade); `db/models/model_version.py`
- `repositories/model_version.py` (extend), `services/admin_models.py`, `routers/admin.py`, `schemas/admin.py`
- Tests: `backend/tests/integration/test_admin_models_api.py`, `backend/tests/db/test_migrations.py` (extend)

**API (all `admin_only`):**
- `GET /admin/models`: versions with manifest metrics and `is_active`.
- `POST /admin/models/sync`: scan `model_registry_path` for `v*/manifest.json` and insert unknown versions as inactive. Invalid manifests are skipped and reported in the response.
- `POST /admin/models/{version}/activate`: run `load_version` **first**. Only if it succeeds, flip `is_active` and set `activated_at` in one transaction, then `model_holder.swap`.
- `POST /admin/models/rollback`: activate the most recently activated version other than the current one; 409 if there is none.

**Tests:**
- Viewer → 403; no token → 401.
- Activate a valid version → 200, and the next `/recommendations` reports the new `model_version`.
- Activate a corrupt version → 400 `INVALID_MODEL_VERSION`, and the old version stays active and is still served (Review Focus 4).
- Rollback restores the previous version; rollback with no history → 409.
- Sync is idempotent.

**Commit:** `feat(admin): add model sync, activate and rollback`

### Task 4.2: Retrain as a background job

**Files:**
- Backend: `services/admin_jobs.py` and `routers/admin.py`. `POST /admin/retrain` → 202 `{job_id}` and writes `model_registry/jobs/<job_id>.json` `{status: "queued", config, requested_by, created_at}` atomically. `GET /admin/retrain/{job_id}` returns the status.
- ML: `ml/src/worker.py` and the `cli.py worker --poll-seconds 10` subcommand. It claims the oldest queued job by renaming it to `.running`, runs `run_training`, then writes `succeeded` with the version or `failed` with the error. Add a `ml-worker` service to compose (profile `ml`).
- Tests: `backend/tests/integration/test_admin_retrain_api.py`, `ml/tests/test_worker.py`

**Tests:**
- 202 and a job file is written; viewer → 403.
- An unknown job id → 404.
- The worker processes a queued tiny-fixture job and reaches `succeeded` with a new `vNNN`.
- A failing config leads to `failed` with the error message.
- Two workers never claim the same job (the rename is atomic).

**Note:** no training happens in the HTTP process (§5.2). The admin runs Sync, then Activate, after the job succeeds.

**Commit:** `feat(admin): trigger retraining as a background job`

### Task 4.3: Admin stats API

**Files:** `repositories/stats.py`, `services/admin_stats.py`, `routers/admin.py` (`GET /admin/stats?days=30`), tests.

**Response:**
```text
{users_total, ratings_total, active_users_7d, recommendations_served, latency_ms_p50, latency_ms_p95,
 feedback_by_kind{thumbs_up, thumbs_down, not_interested}, reason_type_share{content, collaborative, popular},
 daily[{date, recommendations, p95_ms}], top_recommended[{movie, count}]}
```
p50 and p95 use PostgreSQL `percentile_cont` over `recommendation_logs.latency_ms`.

**Tests:** known seeded logs → exact p95; empty DB → zeros, not nulls or errors; 403 for a viewer.

**Commit:** `feat(admin): add usage and latency stats endpoint`

### Task 4.4: Admin dashboard UI

**Blocked by:** D1 (`recharts`)

**Files:** `src/features/admin/AdminDashboard.tsx`, `ModelsTable.tsx`, `MetricsChart.tsx` (grouped bar chart of NDCG@10 and RMSE per model), `UsageCharts.tsx` (daily recommendations and p95 line), `RetrainPanel.tsx` (polls the job status); `src/api/admin.ts`; an admin-only route guard; tests.

**Tests (§9 "admin activate"):** clicking Activate on v002 calls the endpoint and the row shows "Active"; a failed activation shows the error message; a viewer visiting `/admin` is redirected; the charts render with mocked data.

**Commit:** `feat(frontend): add admin dashboard with metrics and model controls`

### Task 4.5: Export and delete own data

**Files:** `services/user.py`, `routers/users.py`, `repositories/user.py`; tests.

**API:** `GET /users/me/export` → JSON `{user (no password_hash), ratings, feedback, watchlist, generated_at}` with a `Content-Disposition: attachment` header. `DELETE /users/me` → 204: delete the user (cascades) and revoke refresh tokens. Afterwards the access token gets 401.

**Tests:** the export never contains `password_hash`; after the delete, rows for that user are gone from every table and the old access token gets 401; 401 without a token. Frontend: "Download my data" and "Delete account" (with a confirm dialog) on a profile page.

**Commit:** `feat(users): let users export and delete their own data`

### Task 4.6: Statistics and final test-set evaluation (run once)

**Files:** `ml/src/stats.py` and `ml/tests/test_stats.py`; `cli.py evaluate --split test --final`; `Makefile` `eval-final`.

**Interfaces:**
```python
def wilcoxon_paired(a: np.ndarray, b: np.ndarray) -> tuple[float, float]           # (statistic, p), two-sided, zero_method="wilcox"
def bootstrap_ci(values: np.ndarray, n_resamples: int = 10000, alpha: float = 0.05, seed: int = 42) -> tuple[float, float, float]  # (mean, lo, hi)
def compare_to(reference: str, reports: Sequence[ModelReport], metric: str) -> pd.DataFrame  # p-value + CI of differences, per model
```

**Tests:** `wilcoxon_paired` matches `scipy.stats.wilcoxon` on fixed arrays; the CI contains the mean; the CI is deterministic with its seed; the CI of a constant array is (c, c, c).

**Run (once, at the end of the week-14 code freeze):**
- [ ] `make eval-final` on the 25M subset and ML-1M → `ml/reports/final_test_*.{csv,md,png}`, Wilcoxon of M5 against each of M0, M2, M3, M4 on per-user RMSE and NDCG@10, and bootstrap CIs.
- [ ] Write `docs/evaluation/report.md`: protocol, subset, results, RQ1/RQ2 answers, and limitations. Report every result as measured.

**Commit:** `feat(ml): add significance tests and final test-set evaluation`

### Task 4.7: Test completeness and security review

**Files:** `docs/testing/security-checklist.md` (OWASP Top 10 2021, one row each with status and evidence), `docs/testing/test-report.md`; any missing tests from the §9 table.

**Checks:**
- Backend coverage ≥ 70% (a CI gate already exists).
- Frontend tests cover onboarding, rating widget, recommendation list and admin activate.
- `npm audit --omit=dev` shows no high findings.
- Dependabot is enabled (`.github/dependabot.yml`).
- `.env` is not tracked, and git history has no secrets (`git log -p | grep -i "secret\|api_key"` is reviewed by hand).

**Commit:** `docs(testing): add security checklist and test report`

### Task 4.8: Load test

**Blocked by:** D1 (`locust`)

**Files:** `backend/tests/load/locustfile.py` (a user logs in once, then `GET /recommendations` with think time 1–3 s); `scripts/seed_load_users.py` (50 users with 20 ratings each); `Makefile` `loadtest` (`locust --headless -u 50 -r 5 -t 5m --csv ml/reports/load/run`); `docs/testing/load-test.md`.

**Done when:** p95 of `GET /recommendations` is ≤ 500 ms at 50 users with one Uvicorn worker (D7), and the report shows the hardware used and the CSV numbers. If p95 is over 500 ms, profile `engine.score` first. Redis caching is the fallback, and caching must be invalidated on rating or feedback writes.

**Commit:** `test(perf): add Locust load test and results`

### Task 4.9: Production deployment

**Files:**
- `backend/Dockerfile` (a production stage: no `--reload`, `--workers 1 --proxy-headers --forwarded-allow-ips=<nginx>`)
- `infra/docker-compose.prod.yml` (db, backend, nginx; the registry volume)
- `infra/nginx.conf` (TLS, `X-Forwarded-For`, security headers, `/api` proxy)
- `scripts/backup_db.sh`
- `docs/deployment/guide.md` (VM setup, `.env`, migrate, seed with `dataset=ml-25m`, sync and activate a model, frontend on Vercel/Netlify with `VITE_API_BASE_URL`, backups, rollback)
- Modify: CORS origin set to the production frontend URL

**Tests:** `test_rate_limit_uses_forwarded_client_ip` (Review Focus 1): with the app built using proxy headers trusted, two different `X-Forwarded-For` IPs each get their own 5/min budget, while a spoofed header from an untrusted peer does not.

**Done when:** the deployed site passes the Phase 1 + 3 walkthrough over HTTPS, the TMDB notice is visible in the footer (it already exists in `Layout.tsx`), and `/health` reports the active model.

**Commit:** `chore(deploy): add production compose, nginx and deployment guide`

### Task 4.10: User study

**Files:** `docs/user-study/protocol.md`, `consent-form.md`, `tasks.md` (the participant script), `questionnaire.md` (the standard 10 SUS items plus 5-point helpfulness Likert items about explanations), `ml/src/user_study.py`, `ml/tests/test_user_study.py`, `docs/user-study/results.md`.

**Interfaces:**
```python
def sus_score(responses: Sequence[int]) -> float   # 10 answers in 1..5; odd items (x−1), even items (5−x); sum × 2.5
def summarise(df: pd.DataFrame) -> dict[str, float] # mean SUS, 95% bootstrap CI, helpfulness mean/median, n
```

**Tests:** all 3s → 50.0; best-case answers (5, 1, 5, 1, …) → 100.0; worst case → 0.0; a value outside 1..5 → `ValueError`.

**Done when:** at least 20 consented, anonymous participants; responses stored outside the app DB; results report SUS against 68 and answer RQ3 as measured.

**Commit:** `docs(user-study): add protocol, SUS scoring and results`

### Task 4.11: Documentation set and final release

**Steps:**
- [ ] README: overview, stack, setup, schema, AI details, screenshots, results table.
- [ ] `docs/final-report/` (APA, Times New Roman), demo video, slides.
- [ ] Every §1 target has its measured value in one table in the README and the final report.
- [ ] `CHANGELOG.md` `[1.0.0]`; tick Phase 4; PR → `main`; tag `v1.0.0`.

---

## Phase-to-target traceability

| §1 target | Measured in |
|---|---|
| Hybrid best NDCG@10 | 2.13 (val), 3.14 (val), 4.6 (test) |
| Hybrid RMSE lowest, Wilcoxon p < 0.05 | 4.6 |
| Cold start: hybrid beats CF at ≤ 5 ratings | 3.2, 3.14 |
| 100% of recommendations explained | 3.1, 3.6, 3.7 tests; 4.3 `reason_type_share` |
| p95 ≤ 500 ms at 50 users | 4.8 |
| Coverage ≥ 70%, CI green | every task; 4.7 |
| SUS ≥ 68, n ≥ 20 | 4.10 |
