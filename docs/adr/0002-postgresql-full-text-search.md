# ADR 0002: PostgreSQL full-text search for the catalogue

- **Status:** Accepted
- **Date:** 2026-12-06

## Context

Users search the movie catalogue by title and plot keywords. The catalogue holds about 60k movies
(MovieLens with TMDB display metadata). The database is already PostgreSQL 16, and the project is built
by one student with limited time to operate extra infrastructure. Search results must stay consistent
with the same database that stores movies and ratings.

## Decision

- The `movies` table gets a generated `tsvector` column built from `title` and `overview` using the
  `'english'` text search configuration.
- The column has a GIN index. Search queries use `to_tsquery` / `websearch_to_tsquery` against that column,
  ordered by `ts_rank`.
- Plain `LIKE` queries and a separate search engine (Elasticsearch, Meilisearch) are not used.

## Consequences

- No extra service to deploy, secure, monitor or keep in sync with the database.
- Search reads and writes stay inside the same transaction as the rest of the data.
- Ranking quality is adequate for roughly 60k titles, and the index is maintained by PostgreSQL itself.
- Fuzzy and typo-tolerant matching is weak: a misspelt title will often return no results.
- If typo tolerance becomes a requirement, the `pg_trgm` extension can be added later through a new
  migration (migrations are never edited once applied, see AGENTS.md §5.5). Adding an extension is a
  dependency-level change and needs the supervisor's approval first (AGENTS.md §2, §12).
