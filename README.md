# CineMatch

Explainable hybrid movie recommendation web app — Final Year Project (BIT Hons, Lincoln University
College / Phoenix College of Management).

CineMatch learns each user's taste from their ratings and recommends what to watch next, with a
plain-language reason for every suggestion. It blends content-based filtering (TF-IDF + cosine) with
collaborative filtering (item-KNN, SVD) using an adaptive weight that depends on how many ratings a
user has given.

> **Status:** Phase 1 (Foundation) complete: accounts, catalogue search, ratings, EDA, SRS and
> design docs. See [`AGENTS.md`](AGENTS.md) §14 and the
> [implementation plan](docs/superpowers/plans/2026-12-10-cinematch-all-phases.md).

## Stack

FastAPI · Pydantic v2 · PostgreSQL 16 · Redis 7 · scikit-learn / Surprise · React 18 + TypeScript +
Vite + Tailwind · Podman/Docker Compose · GitHub Actions.

## Getting started

Requirements: [Podman](https://podman.io/) with `podman-compose` (Fedora:
`sudo dnf install podman-compose`), GNU Make, Git. Python and Node run inside containers.

```bash
make setup   # creates .env, builds images, installs frontend packages and git hooks
make data    # downloads MovieLens latest-small, 1M and 25M into ml/data/raw (sets="small" for one)
make migrate && make seed   # creates the tables and loads the movie catalogue
make dev     # starts db, redis, backend, frontend
```

Git hooks need pre-commit on the host: `pip install --user pre-commit==4.7.0`, then
`pre-commit install` (or re-run `make setup`).

Data analysis: `make eda` re-runs the EDA notebook, and `make notebook` opens JupyterLab on
http://localhost:8888. Findings: [`docs/evaluation/eda.md`](docs/evaluation/eda.md).

- API: http://localhost:8000/api/v1/health · docs at http://localhost:8000/docs
- Frontend: http://localhost:5173

Before every commit: `make lint && make typecheck && make test`.

## Documentation

- Requirements: [`docs/srs/srs.md`](docs/srs/srs.md)
- Design: [`docs/design/`](docs/design/) (architecture, ERD, data flow)
- API summary: [`docs/api.md`](docs/api.md) (full reference at `/docs`)
- Decisions: [`docs/adr/`](docs/adr/)

## Repository layout

See [`AGENTS.md`](AGENTS.md) §3. Rules for contributors and AI agents live there too.

## Data and licensing

Uses the MovieLens datasets (Harper & Konstan, 2015, *ACM TiiS 5*(4), Article 19) for
non-commercial research; raw data is never committed. This product uses the TMDB API but is not
endorsed or certified by TMDB.

Maintainer: Ankit Shrestha · Supervisor: Mr. Sisab Bhattrai
