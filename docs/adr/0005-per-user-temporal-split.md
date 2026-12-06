# ADR 0005: Per-user temporal split

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

Recommenders are used to predict what a user will rate or watch next. Evaluating them on a random split
lets the model train on ratings made after the ratings it is asked to predict. This leaks future
information into training and inflates the measured metrics. The evaluation must be honest so that the
comparisons in RQ1 and RQ2 are meaningful.

## Decision

- For each user, the latest 20% of ratings (by timestamp) form the test set.
- A further slice of each user's remaining training ratings forms the validation set.
- The global random seed is 42 (AGENTS.md §7.2), set for Python, NumPy and Surprise.
- Hyperparameters are tuned on validation only. The test set is used once, for the final comparison.
- The TF-IDF vocabulary, popularity statistics and bias terms are fitted on training data only.
- Alternatives considered: a random split (leaks future ratings and inflates metrics), leave-one-out
  (one test item per user, which gives weak and noisy estimates), and a global time cutoff (users with
  no ratings after the cutoff would be dropped).

## Consequences

- Evaluation simulates the real task: predicting the future from the past.
- Every user keeps ratings in the test set, so no user is dropped by the split itself.
- Results depend on the timestamps in the dataset and on the subset filters in `ml/configs/data.yaml`,
  which are reported in the evaluation report.
- Changing the split, its ratio or the metrics is a change to the evaluation protocol and needs the
  supervisor's approval first (AGENTS.md §12).
