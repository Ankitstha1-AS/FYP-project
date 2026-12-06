# ADR 0001: Modular monolith with offline training

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

CineMatch needs a web API, a database and a machine-learning pipeline. It is built by one student
over 16 weeks and must answer `GET /recommendations` with p95 ≤ 500 ms at 50 concurrent users.
Training (TF-IDF, item-KNN, SVD) takes seconds to minutes and must never block a request.

## Decision

- One deployable backend (FastAPI) organised in strict layers: router → service → repository,
  with a separate `recommender/` package for pure scoring.
- All training and evaluation lives in `ml/` and runs offline (CLI, background job or separate
  container), never inside an HTTP request.
- The only contract between `ml/` and `backend/` is a versioned artifact directory in
  `model_registry/vNNN/` with a `manifest.json`. The backend loads the active version once at
  startup and hot-swaps it only through the admin "activate" endpoint.

## Consequences

- Simple to develop, test and deploy; no inter-service networking.
- Serving latency depends only on loaded artifacts, not on training cost.
- Models can be retrained, compared and rolled back without code changes.
- If load grew far beyond the project's targets, the recommender could later be split into its own
  service along the same artifact contract.
