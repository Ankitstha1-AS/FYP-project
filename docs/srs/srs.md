# CineMatch — Software Requirements Specification

| | |
|---|---|
| Project | CineMatch: an explainable hybrid movie recommendation web application |
| Programme | BIT (Hons), Lincoln University College / Phoenix College of Management |
| Author | Ankit Shrestha (LC0003002110) |
| Supervisor | Mr. Sisab Bhattrai |
| Version | 1.0 (Phase 1, December 2026) |

## 1. Introduction

### 1.1 Purpose

This document states what CineMatch must do (functional requirements) and how well it must do
it (non-functional requirements). It is the reference for design (`docs/design/`), testing
(`docs/testing/`) and the final evaluation. Requirements carry IDs (`FR-xx`, `NFR-xx`, `UC-xx`)
that the test report and final report refer back to.

### 1.2 Scope

CineMatch learns each viewer's taste from their star ratings and recommends what to watch next,
with a plain-language reason for every suggestion. Recommendations come from a hybrid of a
content-based model (TF-IDF over genres and tags) and collaborative models (item-based KNN and
SVD), blended by a weight that adapts to how many ratings the viewer has given. New viewers
pick at least three genres and rate a few seed movies; viewers with no ratings get popular
movies from the genres they picked.

Out of scope: streaming or linking to video, social features (friends, sharing, comments),
mobile apps, payments, and training models on TMDB data (TMDB is used for posters and
overviews only).

### 1.3 Research questions the system must support

| ID | Question | Evidence required from the system |
|---|---|---|
| RQ1 | Does the hybrid beat each single model on rating and ranking metrics? | Offline evaluation of models M0–M5 (FR-30 to FR-34) |
| RQ2 | Does the adaptive weight help users with few ratings? | Cold-start curve and weight sweep (FR-33) |
| RQ3 | Do users find explanations helpful, and is SUS ≥ 68? | Explanations on every item (FR-21) and a user study (NFR-07) |

### 1.4 Definitions

| Term | Meaning |
|---|---|
| Viewer | A registered user who rates movies and receives recommendations |
| Administrator | A user with the `admin` role who manages model versions and views usage |
| Cold start | A user (or movie) with little or no rating history |
| Model version | A trained set of artifacts plus `manifest.json` in `model_registry/vNNN/` |
| Active model | The one model version currently used to serve recommendations |
| Reason | The explanation attached to a recommendation: `{type, text, evidence[]}` |
| NDCG@K | Normalised Discounted Cumulative Gain over the top K items |
| SUS | System Usability Scale (0–100) |

### 1.5 References

- AGENTS.md — project operating manual (architecture, conventions, targets).
- `docs/adr/0001`–`0005` — architecture decision records.
- Harper, F. M., & Konstan, J. A. (2015). The MovieLens datasets: History and context.
  *ACM Transactions on Interactive Intelligent Systems, 5*(4), Article 19.
- Brooke, J. (1996). SUS: A "quick and dirty" usability scale. In *Usability Evaluation in
  Industry* (pp. 189–194). Taylor & Francis.

## 2. Overall description

### 2.1 Product perspective

CineMatch is a web application: a React single-page app talks to a FastAPI service over a JSON
REST API (`/api/v1`). The service stores users, movies, ratings, feedback and logs in
PostgreSQL. Models are trained offline in a separate container and published as versioned
artifacts; the service loads the active version once at startup and never trains during a
request (ADR 0001).

### 2.2 User classes

| Class | Description | Frequency | Technical skill |
|---|---|---|---|
| Viewer | Rates movies, browses, gets recommendations | Daily or weekly | General web user |
| Administrator | Activates or rolls back models, triggers retraining, reads metrics | Occasional | Technical (the developer) |
| Visitor (not signed in) | Browses and searches the catalogue | Occasional | General web user |

### 2.3 Operating environment

- Browsers: current Chrome, Firefox, Edge and Safari, desktop and mobile widths.
- Server: Linux containers (Docker or Podman); PostgreSQL 16; Python 3.11.
- Production: API on a VM or free-tier host behind HTTPS; frontend on Vercel or Netlify.

### 2.4 Constraints

- Training data: MovieLens only (25M subset primary, 1M benchmark, latest-small for development).
  MovieLens is licensed for non-commercial research; raw files are never redistributed.
- TMDB data is display-only, cached for at most 6 months, and the TMDB notice appears in the
  footer.
- The project runs over 16 weeks (14 Dec 2026 – 4 Apr 2027) with one developer.

### 2.5 Assumptions and dependencies

- MovieLens downloads remain available from GroupLens.
- A TMDB API key is available for poster and overview caching.
- MovieLens contains no user with fewer than 20 ratings, so cold-start behaviour is evaluated
  by revealing a few of each user's ratings (see `docs/evaluation/eda.md`).

## 3. Functional requirements

Priority: **M** = must have, **S** = should have. Status reflects December 2026.

### 3.1 Accounts and security

| ID | Requirement | Priority | Phase | Status |
|---|---|---|---|---|
| FR-01 | A visitor can register with email, display name and a password of 8–128 characters; duplicate emails are rejected (409). | M | 1 | Done |
| FR-02 | A user can sign in with email and password and receives an access token (15 min) and a refresh token (7 days). | M | 1 | Done |
| FR-03 | A refresh token can be exchanged once for a new token pair; the used token stops working (rotation). Presenting an already-used token is treated as theft and signs out all of that user's sessions. | M | 1 | Done |
| FR-04 | A user can sign out, which revokes their refresh token. | M | 1 | Done |
| FR-05 | Sign-in and registration are limited to 5 requests per minute per client IP; refresh and sign-out to 30; excess requests get 429 with a retry time. | M | 1 | Done |
| FR-06 | A signed-in user can view their own profile (`GET /users/me`). | M | 1 | Done |
| FR-07 | A user can download all their data as JSON (`GET /users/me/export`). | M | 4 | Planned |
| FR-08 | A user can delete their account and all their data (`DELETE /users/me`). | M | 4 | Planned |

### 3.2 Catalogue and ratings

| ID | Requirement | Priority | Phase | Status |
|---|---|---|---|---|
| FR-10 | Anyone can browse the catalogue, paginated (`page`, `page_size`). | M | 1 | Done |
| FR-11 | Anyone can filter the catalogue by genre and by a year range; an inverted range is rejected (400). | M | 1 | Done |
| FR-12 | Anyone can search titles and overviews by text (PostgreSQL full-text search). | M | 1 | Done |
| FR-13 | Anyone can open a movie page with title, year, genres, poster and overview. | M | 1 | Done |
| FR-14 | A signed-in viewer can rate a movie from 0.5 to 5.0 stars in half-star steps, change the rating, or remove it. | M | 1 | Done |
| FR-15 | A viewer can list their own ratings, most recently changed first. | M | 1 | Done |
| FR-16 | A viewer can add movies to a watchlist, remove them, and list them. | S | 3 | Planned |

### 3.3 Recommendations and explanations

| ID | Requirement | Priority | Phase | Status |
|---|---|---|---|---|
| FR-20 | A signed-in viewer receives a ranked top-N list of movies they have not rated (`GET /recommendations`, N = 10 by default, at most 50). | M | 3 | Planned |
| FR-21 | Every recommended movie carries a reason `{type, text, evidence[]}` of type `content` (names the viewer's highly rated movies and shared tags/genres), `collaborative` (names the neighbour movies behind the score) or `popular` (cold-start fallback naming a picked genre). Reasons come from the model's actual signals. | M | 3 | Planned |
| FR-22 | A new viewer is asked to pick at least 3 genres and can then rate seed movies drawn from those genres. | M | 3 | Planned |
| FR-23 | A viewer with no ratings receives popular movies from the genres they picked. | M | 3 | Planned |
| FR-24 | A viewer can give thumbs up, thumbs down or "not interested" on a recommendation; the list re-ranks on the next request, and "not interested" or thumbs-down movies are not recommended again. | M | 3 | Planned |
| FR-25 | A movie page shows a row of similar movies. | S | 3 | Planned |
| FR-26 | A viewer can restrict recommendations to a mood (a cluster of similar movies) and move a discovery slider that trades accuracy for less popular movies. | S | 3 | Planned |
| FR-27 | Each served recommendation list is logged with the model version, items, reasons and latency. | M | 3 | Planned |

### 3.4 Models and evaluation (offline)

| ID | Requirement | Priority | Phase | Status |
|---|---|---|---|---|
| FR-30 | The ML pipeline downloads MovieLens, records the dataset's SHA-256, applies documented subset filters, and splits each user's ratings by time (latest 20% test; a further slice of training as validation). | M | 2 | Planned |
| FR-31 | The pipeline trains M0 (bias baseline), M1 (popularity), M2 (TF-IDF content), M3 (item-KNN), M4 (SVD) and M5 (adaptive hybrid) with seed 42. | M | 2–3 | Planned |
| FR-32 | Evaluation reports RMSE and MAE; Precision, Recall and NDCG at K = 5, 10, 20 (relevant = rating ≥ 4.0, ranked against all unrated items); catalogue coverage, intra-list diversity and novelty. | M | 2 | Planned |
| FR-33 | Evaluation runs a cold-start curve (1, 3, 5, 10, 20, 50 revealed ratings) and a hybrid-weight sweep (0 to 1, step 0.1). | M | 3 | Planned |
| FR-34 | The final comparison on the test set (used once) reports paired Wilcoxon signed-rank tests and bootstrap 95% confidence intervals over users. | M | 4 | Planned |
| FR-35 | Each trained version is written to `model_registry/vNNN/` with a complete `manifest.json` (version, dates, git commit, dataset name and hash, split, seed, hyperparameters, metrics, Python and library versions, active flag). | M | 2 | Planned |

### 3.5 Administration

| ID | Requirement | Priority | Phase | Status |
|---|---|---|---|---|
| FR-40 | Only users with the `admin` role can use `/api/v1/admin/*` (others get 403). | M | 3–4 | Planned |
| FR-41 | An administrator can list model versions with their metrics, activate a version, and roll back to the previously active one; a version that fails validation is never activated. | M | 4 | Planned |
| FR-42 | An administrator can trigger retraining, which runs as a background job outside the API process, and can follow its status. | M | 4 | Planned |
| FR-43 | An administrator can see a dashboard of model metrics (tables and charts) and usage statistics (users, ratings, recommendations served, latency percentiles, feedback). | M | 4 | Planned |

### 3.6 General

| ID | Requirement | Priority | Phase | Status |
|---|---|---|---|---|
| FR-50 | The API reports its health and the active model version (`GET /health`). | M | 1, 3 | Partial: health and app version done; active model version added in Phase 3 |
| FR-51 | Every page shows the notice "This product uses the TMDB API but is not endorsed or certified by TMDB." | M | 1 | Done |
| FR-52 | All API errors use one envelope: `{ "error": { "code", "message", "details" } }`. | M | 1 | Done |

## 4. Non-functional requirements

NFR-01 to NFR-07 are the project's success targets (AGENTS.md §1), copied exactly.

| ID | Area | Requirement | Measured in |
|---|---|---|---|
| NFR-01 | Ranking | Hybrid (M5) has the best **NDCG@10** of all models | Final evaluation report |
| NFR-02 | Rating error | Hybrid RMSE lower than every single model; Wilcoxon p < 0.05 | Final evaluation report |
| NFR-03 | Cold start | Hybrid beats collaborative-only models for users with ≤ 5 ratings | Cold-start experiment |
| NFR-04 | Explainability | **100%** of recommendations carry a reason | Engine tests; served-reason share in admin stats |
| NFR-05 | Performance | p95 latency of `GET /recommendations` **≤ 500 ms** at 50 concurrent users | Locust load test |
| NFR-06 | Quality | Backend test coverage **≥ 70%**; CI green on `main` | CI |
| NFR-07 | Usability | SUS **≥ 68** from ≥ 20 participants | User study |
| NFR-08 | Security | Passwords hashed with argon2id and never logged or returned; JWT secret from the environment (refused in production if weak); CORS limited to the frontend origin; HTTPS in production; OWASP Top 10 checklist reviewed before release. | Security checklist |
| NFR-09 | Privacy | Minimum personal data (email, display name); users can export and delete their data; user-study responses are anonymous and stored apart from accounts. | Test report; study protocol |
| NFR-10 | Accessibility | Labelled inputs, full keyboard operation (including the star rating), visible focus and WCAG AA contrast. | Frontend tests; manual check |
| NFR-11 | Reproducibility | A training run is reproducible from its manifest: same data hash, config, seed and library versions give the same metrics. | Re-run in Phase 2 |
| NFR-12 | Maintainability | Layered backend (router → service → repository); `mypy --strict` and Ruff pass; one ADR per significant design decision. | CI; `docs/adr/` |
| NFR-13 | Availability of serving | Recommendations never trigger training; a failed model activation leaves the previous model serving. | Admin API tests |

## 5. Use cases

### 5.1 Use-case diagram

```mermaid
flowchart LR
    Visitor([Visitor])
    Viewer([Viewer])
    Admin([Administrator])
    Worker([ML worker])

    subgraph CineMatch
        UC01[UC-01 Register]
        UC02[UC-02 Sign in / out]
        UC03[UC-03 Browse and search catalogue]
        UC04[UC-04 Rate a movie]
        UC05[UC-05 Complete onboarding]
        UC06[UC-06 Get explained recommendations]
        UC07[UC-07 Give feedback on a recommendation]
        UC08[UC-08 Manage watchlist]
        UC09[UC-09 Export or delete my data]
        UC10[UC-10 Activate or roll back a model]
        UC11[UC-11 Trigger retraining]
        UC12[UC-12 View dashboard]
    end

    Visitor --> UC01
    Visitor --> UC03
    Viewer --> UC02
    Viewer --> UC03
    Viewer --> UC04
    Viewer --> UC05
    Viewer --> UC06
    Viewer --> UC07
    Viewer --> UC08
    Viewer --> UC09
    Admin --> UC10
    Admin --> UC11
    Admin --> UC12
    UC11 -.-> Worker
```

### 5.2 Use-case descriptions

**UC-01 Register** (FR-01) · Actor: Visitor
- Pre: not signed in.
- Main flow: 1. Visitor opens Register. 2. Enters email, display name and password. 3. System
  validates and creates a viewer account. 4. System signs the viewer in; from Phase 3 it then
  starts onboarding (UC-05).
- Alternatives: 3a. Email already used → "An account with this email already exists." 3b.
  Invalid email or short password → field-level errors. 3c. More than 5 attempts in a minute →
  "Too many requests. Try again in N seconds."

**UC-02 Sign in / out** (FR-02 to FR-05)
- Main flow: 1. Viewer enters email and password. 2. System returns a token pair. 3. The app
  refreshes the session silently when the access token expires. 4. Sign out revokes the
  refresh token.
- Alternatives: 2a. Wrong credentials → generic "Incorrect email or password" (does not reveal
  which). 3a. Refresh token expired → viewer is signed out. 3b. Refresh token
  reused (possible theft) → every session of that user is revoked.

**UC-03 Browse and search catalogue** (FR-10 to FR-13) · Actor: Visitor or Viewer
- Main flow: 1. Open catalogue. 2. Optionally type a search, pick a genre, set years. 3. System
  shows a page of matching movies. 4. Open a movie page.
- Alternatives: 3a. No matches → empty state. 2a. Year "from" after "to" → validation message.

**UC-04 Rate a movie** (FR-14, FR-15)
- Pre: signed in.
- Main flow: 1. On a movie page, choose 0.5–5 stars (mouse or keyboard). 2. System saves the
  rating. 3. The next recommendation request uses it.
- Alternatives: 1a. Remove the rating. 1b. Not signed in → prompt to sign in.

**UC-05 Complete onboarding** (FR-22, FR-23)
- Pre: signed in with fewer than 3 picked genres.
- Main flow: 1. System shows genres. 2. Viewer picks at least 3. 3. System shows seed movies
  popular in those genres. 4. Viewer rates some (optional). 5. Viewer reaches recommendations.
- Alternatives: 2a. Fewer than 3 picked → Continue stays disabled. 4a. No seeds rated → popular
  recommendations with `popular` reasons.

**UC-06 Get explained recommendations** (FR-20, FR-21, FR-26, FR-27)
- Pre: signed in; an active model exists.
- Main flow: 1. Viewer opens Home. 2. System scores unrated movies with the active model,
  ranks them and attaches a reason to each. 3. Viewer reads the reason and can expand "Why?"
  to see the evidence.
- Alternatives: 2a. No ratings → popular in picked genres. 2b. No active model → "Recommendations
  are not available yet." 1a. Viewer selects a mood or moves the discovery slider → list
  re-ranks.

**UC-07 Give feedback** (FR-24)
- Main flow: 1. Viewer presses thumbs up, thumbs down or Not interested. 2. System records it.
  3. List refreshes; movies marked not interested or thumbs-down are gone; movies similar to a
  thumbs-up rise.

**UC-08 Manage watchlist** (FR-16) — add from a movie page or card, remove, view the list.

**UC-09 Export or delete my data** (FR-07, FR-08)
- Main flow (delete): 1. Viewer chooses Delete account. 2. System asks for confirmation.
  3. System deletes the account, ratings, feedback, watchlist and logs, and signs out.

**UC-10 Activate or roll back a model** (FR-41) · Actor: Administrator
- Main flow: 1. Admin opens Models. 2. Chooses Activate on a version. 3. System validates and
  loads it, then switches serving to it. 4. Dashboard shows it as active.
- Alternatives: 3a. Version invalid → error shown; the previous model keeps serving. 2a.
  Roll back → the previously active version is activated.

**UC-11 Trigger retraining** (FR-42) — Admin starts a job; the ML worker trains and registers a
new inactive version; Admin follows the job status and activates the version when ready (UC-10).

**UC-12 View dashboard** (FR-43) — Admin sees model metrics per version and usage charts.

## 6. External interfaces

- **User interface:** responsive web pages: Sign in, Register, Onboarding, Home
  (recommendations), Catalogue, Movie, Watchlist, Profile, Admin.
- **API:** REST/JSON under `/api/v1`, documented by OpenAPI at `/docs` and summarised in `docs/api.md`.
- **TMDB API:** read-only, to cache posters and overviews; requests made offline by a command,
  never per page view.
- **Model registry:** directory contract between the ML pipeline and the API (AGENTS.md §5.3).

## 7. Traceability

Task IDs refer to `docs/superpowers/plans/2026-12-10-cinematch-all-phases.md`.

| Requirement | Plan task(s) |
|---|---|
| FR-01 – FR-06, FR-10 – FR-15, FR-50 (health part), FR-51, FR-52 | Built in Phase 1 (`feature/auth`, `feature/catalogue-api`, `feature/ratings-api`, `feature/frontend-auth-catalogue`, `fix/auth-refresh-rate-limit`) |
| FR-07, FR-08 | 4.5 |
| FR-16 | 3.11 |
| FR-20, FR-27 | 3.4, 3.5, 3.7, 3.9 |
| FR-50 (active model part) | 3.4 |
| FR-21 | 3.1, 3.6, 3.7 |
| FR-22, FR-23 | 3.8 |
| FR-24 | 3.10 |
| FR-25 | 3.12 |
| FR-26 | 3.3, 3.13 |
| FR-30 | 1.2, 2.2, 2.3, 2.4 |
| FR-31 | 2.7 – 2.10, 3.1 |
| FR-32 | 2.5, 2.11 |
| FR-33 | 3.2 |
| FR-34 | 4.6 |
| FR-35 | 2.12 |
| FR-40, FR-41 | 4.1 |
| FR-42 | 4.2 |
| FR-43 | 4.3, 4.4 |
| NFR-01 – NFR-03 | 2.13, 3.14, 4.6 |
| NFR-04 | 3.1, 3.6, 3.7, 4.3 |
| NFR-05 | 4.8 |
| NFR-06 | every task; 4.7 |
| NFR-07 | 4.10 |
| NFR-08, NFR-09 | 4.5, 4.7, 4.9, 4.10 |
| NFR-10 | 3.8, 3.9, 3.13, 4.4 |
| NFR-11 | 2.12, 2.13 |
| NFR-12 | every task |
| NFR-13 | 3.4, 4.1, 4.2 |
