# ADR 0003: scikit-surprise for collaborative models

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

The collaborative models (SVD as M4, and item-based KNN as M3 in the comparisons) need a well-tested
implementation with explicit rating data handling and reproducible seeds. The project must also install
cleanly on a student machine and in CI. Earlier builds of `scikit-surprise` 1.1.4 failed against NumPy 2.

## Decision

- Use `scikit-surprise==1.1.5`, pinned exactly in `pyproject.toml`.
- Use Surprise for SVD (M4) and item-KNN baseline comparisons, and set its random seed from the global
  seed 42 (AGENTS.md §7.2).
- Alternatives considered: `implicit`, `LightFM`, and a custom NumPy SVD. The custom NumPy SVD is kept
  as the documented fallback in `ml/src/models/svd.py` (AGENTS.md §17) and is not the primary path.

## Consequences

- Python must be 3.10 to 3.12 (AGENTS.md §2 sets 3.11 as the default). All ML work therefore runs in a
  Python 3.11 container, so host Python versions do not matter.
- Installing Surprise requires a clean virtual environment; build failures are handled by the
  troubleshooting steps in AGENTS.md §17.
- Adding or upgrading Surprise, or switching to any alternative library, is a dependency change and
  needs the supervisor's approval first (AGENTS.md §2, §12).
- If Surprise cannot be built, the NumPy SVD fallback is used; the manifest must record the library
  actually used (AGENTS.md §5.3).
