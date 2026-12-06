# ADR 0004: Adaptive hybrid weighting

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

CineMatch combines a content model (C(u,i), TF-IDF + cosine) with collaborative models
(R(u,i), item-KNN and SVD). Collaborative filtering is strong for users with many ratings but has little
signal for new users, while content scores work from the first rating. A single fixed blend therefore
serves neither group well. Research question RQ2 asks whether an adaptive weight helps users with few
ratings.

## Decision

- Hybrid score: `S(u,i) = α(n_u)·C(u,i) + (1 − α(n_u))·R(u,i)`, where
  `α(n_u) = α_min + (α_max − α_min)·exp(−λ·n_u)` and `n_u` is the number of ratings user `u` has given.
- Content scores and collaborative scores are normalised to [0, 1] before blending.
- `α_max`, `α_min` and `λ` are tuned on validation data only. The test set is not used for tuning
  (AGENTS.md §7.2). The values are stored in `hybrid.json` in the model registry.
- Alternatives considered: a fixed weight, a switching hybrid (choose one model by rating count), and a
  learned meta-model. The learned meta-model was rejected because the data and time available are too
  limited to train it reliably.

## Consequences

- Users with few ratings lean on content scores, which addresses cold start. Users with many ratings
  lean on collaborative scores.
- The weight is a smooth function of rating count, so there are no abrupt jumps when a user crosses a
  threshold.
- The weight sweep (0 to 1, step 0.1) and the cold-start curve (AGENTS.md §7.4) are required evaluation
  outputs and are the evidence used to answer RQ2.
- Whether the adaptive weight actually helps is an empirical question; results are reported as measured,
  including if the hybrid does not beat a baseline (AGENTS.md §7.4).
