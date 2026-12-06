# CineMatch

Explainable hybrid movie recommendation web app — Final Year Project (BIT Hons, Lincoln University
College / Phoenix College of Management).

CineMatch learns each user's taste from their ratings and recommends what to watch next, with a
plain-language reason for every suggestion. It blends content-based filtering (TF-IDF + cosine) with
collaborative filtering (item-KNN, SVD) using an adaptive weight that depends on how many ratings a
user has given.

> **Status:** project scaffold (Phase 1, week 1). See [`AGENTS.md`](AGENTS.md) §14 for the plan.

## Stack

FastAPI · Pydantic v2 · PostgreSQL 16 · Redis 7 · scikit-learn / Surprise · React 18 + TypeScript +
Vite + Tailwind · Podman/Docker Compose · GitHub Actions.

## Getting started

Requirements: [Podman](https://podman.io/) with `podman-compose` (Fedora:
`sudo dnf install podman-compose`), GNU Make, Git. Python and Node run inside containers.

```bash
make setup   # creates .env from .env.example and builds images
make dev     # starts db, redis, backend, frontend
```

- API: http://localhost:8000/api/v1/health · docs at http://localhost:8000/docs
- Frontend: http://localhost:5173

Before every commit: `make lint && make typecheck && make test`.

## Repository layout

See [`AGENTS.md`](AGENTS.md) §3. Rules for contributors and AI agents live there too.

## Data and licensing

Uses the MovieLens datasets (Harper & Konstan, 2015, *ACM TiiS 5*(4), Article 19) for
non-commercial research; raw data is never committed. This product uses the TMDB API but is not
endorsed or certified by TMDB.

Maintainer: Ankit Shrestha · Supervisor: Mr. Sisab Bhattrai
