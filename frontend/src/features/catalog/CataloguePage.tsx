import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { errorMessage } from "../../api/client";
import { useGenres, useMovies } from "../../api/movies";
import { MovieCard } from "../../components/MovieCard";
import { useDebouncedCallback } from "../../hooks/useDebouncedCallback";

export const PAGE_SIZE = 20;
const SEARCH_DEBOUNCE_MS = 300;

/** Free-text filters, typed into inputs and copied to the URL after a pause. */
interface Draft {
  q: string;
  yearFrom: string;
  yearTo: string;
}

function toInt(value: string): number | undefined {
  const year = Number.parseInt(value, 10);
  return Number.isNaN(year) ? undefined : year;
}

const inputClass =
  "rounded-md border border-slate-600 bg-slate-900 px-3 py-2 text-slate-100 placeholder:text-slate-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400";
const buttonClass =
  "rounded-md border border-slate-600 px-4 py-2 text-slate-100 hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-amber-400 disabled:cursor-not-allowed disabled:opacity-50";

export function CataloguePage(): JSX.Element {
  // The URL query string is the source of truth for filters and page.
  const [params, setParams] = useSearchParams();
  const urlDraft: Draft = {
    q: params.get("q") ?? "",
    yearFrom: params.get("year_from") ?? "",
    yearTo: params.get("year_to") ?? "",
  };
  const genre = params.get("genre") ?? "";
  const page = Math.max(1, toInt(params.get("page") ?? "") ?? 1);

  const [draft, setDraft] = useState(urlDraft);
  // When the URL changes from outside (back button, "Clear filters"), show its values.
  const urlKey = JSON.stringify(urlDraft);
  const [syncedKey, setSyncedKey] = useState(urlKey);
  if (urlKey !== syncedKey) {
    setSyncedKey(urlKey);
    setDraft(urlDraft);
  }

  const movies = useMovies({
    page,
    page_size: PAGE_SIZE,
    q: urlDraft.q.trim() || undefined,
    genre: genre || undefined,
    year_from: toInt(urlDraft.yearFrom),
    year_to: toInt(urlDraft.yearTo),
  });
  const genres = useGenres();

  /** Apply filter changes; any filter change goes back to page 1. */
  function updateFilters(changes: Record<string, string>): void {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        for (const [key, value] of Object.entries(changes)) {
          if (value) next.set(key, value);
          else next.delete(key);
        }
        next.delete("page");
        return next;
      },
      { replace: true },
    );
  }

  const commitDraft = useDebouncedCallback((next: Draft) => {
    updateFilters({ q: next.q, year_from: next.yearFrom, year_to: next.yearTo });
  }, SEARCH_DEBOUNCE_MS);

  function changeDraft(changes: Partial<Draft>): void {
    const next = { ...draft, ...changes };
    setDraft(next);
    commitDraft(next);
  }

  function goToPage(target: number): void {
    setParams((prev) => {
      const next = new URLSearchParams(prev);
      if (target > 1) next.set("page", String(target));
      else next.delete("page");
      return next;
    });
  }

  const totalPages = movies.data ? Math.max(1, Math.ceil(movies.data.total / PAGE_SIZE)) : 1;

  return (
    <section className="flex flex-col gap-6">
      <h1 className="text-2xl font-bold">Browse movies</h1>

      <form
        role="search"
        onSubmit={(event) => event.preventDefault()}
        className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1fr]"
      >
        <div className="flex flex-col gap-1">
          <label htmlFor="search" className="text-sm font-medium text-slate-200">
            Search
          </label>
          <input
            id="search"
            type="search"
            placeholder="Title or plot"
            value={draft.q}
            onChange={(event) => changeDraft({ q: event.target.value })}
            className={inputClass}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="genre" className="text-sm font-medium text-slate-200">
            Genre
          </label>
          <select
            id="genre"
            value={genre}
            onChange={(event) => updateFilters({ genre: event.target.value })}
            className={inputClass}
          >
            <option value="">All genres</option>
            {genres.data?.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="year_from" className="text-sm font-medium text-slate-200">
            Year from
          </label>
          <input
            id="year_from"
            type="number"
            inputMode="numeric"
            value={draft.yearFrom}
            onChange={(event) => changeDraft({ yearFrom: event.target.value })}
            className={inputClass}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="year_to" className="text-sm font-medium text-slate-200">
            Year to
          </label>
          <input
            id="year_to"
            type="number"
            inputMode="numeric"
            value={draft.yearTo}
            onChange={(event) => changeDraft({ yearTo: event.target.value })}
            className={inputClass}
          />
        </div>
      </form>

      {movies.isPending ? (
        <p role="status" className="text-slate-300">
          Loading movies…
        </p>
      ) : movies.isError ? (
        <div role="alert" className="flex flex-col items-start gap-3 rounded-md bg-red-950 p-4">
          <p className="text-red-200">Could not load movies: {errorMessage(movies.error)}</p>
          <button type="button" onClick={() => void movies.refetch()} className={buttonClass}>
            Try again
          </button>
        </div>
      ) : movies.data.items.length === 0 ? (
        <div className="flex flex-col items-start gap-2">
          <p className="text-slate-300">No movies match your filters.</p>
          <Link to="/" className="text-amber-300 underline">
            Clear filters
          </Link>
        </div>
      ) : (
        <>
          <p aria-live="polite" className="text-sm text-slate-300">
            {movies.data.total} {movies.data.total === 1 ? "movie" : "movies"}
          </p>
          <ul
            className={`grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 ${movies.isPlaceholderData ? "opacity-60" : ""}`}
          >
            {movies.data.items.map((movie) => (
              <li key={movie.id}>
                <MovieCard movie={movie} />
              </li>
            ))}
          </ul>
          <nav aria-label="Pagination" className="flex items-center justify-center gap-4">
            <button
              type="button"
              onClick={() => goToPage(page - 1)}
              disabled={page <= 1}
              className={buttonClass}
            >
              Previous
            </button>
            <span className="text-slate-300">
              Page {page} of {totalPages}
            </span>
            <button
              type="button"
              onClick={() => goToPage(page + 1)}
              disabled={page >= totalPages}
              className={buttonClass}
            >
              Next
            </button>
          </nav>
        </>
      )}
    </section>
  );
}
