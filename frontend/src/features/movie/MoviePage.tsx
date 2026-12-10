import { Link, useLocation, useParams } from "react-router-dom";

import { ApiError, errorMessage } from "../../api/client";
import { useMovie } from "../../api/movies";
import { useDeleteRating, useMyRating, useRateMovie } from "../../api/ratings";
import type { MovieDetail } from "../../api/types";
import { Poster } from "../../components/Poster";
import { StarRating } from "../../components/StarRating";
import { useAuth } from "../auth/AuthProvider";
import type { AuthRedirectState } from "../auth/LoginPage";

function NotFound(): JSX.Element {
  return (
    <section className="flex flex-col items-start gap-3">
      <h1 className="text-2xl font-bold">Movie not found</h1>
      <Link to="/" className="text-amber-300 underline">
        Back to the catalogue
      </Link>
    </section>
  );
}

function RatingPanel({ movieId }: { movieId: number }): JSX.Element {
  const { user, isLoading } = useAuth();
  const location = useLocation();
  const rating = useMyRating(movieId, user !== null);
  const rate = useRateMovie(movieId);
  const clear = useDeleteRating(movieId);

  if (isLoading) return <p className="text-slate-300">Loading your rating…</p>;
  if (!user) {
    const state: AuthRedirectState = { from: location.pathname + location.search };
    return (
      <p className="text-slate-300">
        <Link to="/login" state={state} className="text-amber-300 underline">
          Sign in
        </Link>{" "}
        to rate this movie.
      </p>
    );
  }
  if (rating.isPending) return <p className="text-slate-300">Loading your rating…</p>;
  if (rating.isError) {
    return (
      <p role="alert" className="text-red-300">
        {errorMessage(rating.error)}
      </p>
    );
  }

  // Show the score being saved straight away, then whatever the server confirmed.
  const score = rate.isPending ? rate.variables : clear.isPending ? null : rating.data?.score;
  const failure = rate.error ?? clear.error;

  return (
    <div className="flex flex-col items-start gap-2">
      <StarRating
        value={score ?? null}
        onChange={(next) => {
          clear.reset();
          rate.mutate(next);
        }}
      />
      <p className="text-sm text-slate-300" aria-live="polite">
        {score ? `Your rating: ${score} out of 5` : "Not rated yet"}
      </p>
      {score != null && (
        <button
          type="button"
          onClick={() => {
            rate.reset();
            clear.mutate();
          }}
          className="text-sm text-amber-300 underline focus-visible:outline-2 focus-visible:outline-amber-400"
        >
          Clear rating
        </button>
      )}
      {failure && (
        <p role="alert" className="text-sm text-red-300">
          Could not save your rating: {errorMessage(failure)}
        </p>
      )}
    </div>
  );
}

function MovieDetails({ movie }: { movie: MovieDetail }): JSX.Element {
  return (
    <article className="grid gap-6 sm:grid-cols-[minmax(0,15rem)_1fr]">
      <Poster title={movie.title} posterPath={movie.poster_path} />
      <div className="flex flex-col gap-4">
        <div>
          <h1 className="text-3xl font-bold">{movie.title}</h1>
          <p className="text-slate-300">
            {movie.year ?? "Year unknown"}
            {movie.genres.length > 0 && ` · ${movie.genres.join(", ")}`}
          </p>
        </div>
        <p className="max-w-prose text-slate-200">{movie.overview || "No overview yet."}</p>
        {movie.imdb_id && (
          <a
            href={`https://www.imdb.com/title/${movie.imdb_id}/`}
            target="_blank"
            rel="noreferrer"
            className="self-start text-amber-300 underline"
          >
            View on IMDb <span className="sr-only">(opens in a new tab)</span>
          </a>
        )}
        <section aria-labelledby="rating-heading" className="flex flex-col gap-2">
          <h2 id="rating-heading" className="text-lg font-semibold">
            Your rating
          </h2>
          <RatingPanel movieId={movie.id} />
        </section>
      </div>
    </article>
  );
}

export function MoviePage(): JSX.Element {
  const { id } = useParams();
  const movieId = Number(id);
  const valid = Number.isInteger(movieId) && movieId > 0;
  const movie = useMovie(valid ? movieId : 0);

  if (!valid) return <NotFound />;
  if (movie.isPending) {
    return (
      <p role="status" className="text-slate-300">
        Loading movie…
      </p>
    );
  }
  if (movie.isError) {
    if (movie.error instanceof ApiError && movie.error.status === 404) return <NotFound />;
    return (
      <p role="alert" className="text-red-300">
        Could not load this movie: {errorMessage(movie.error)}
      </p>
    );
  }
  return <MovieDetails movie={movie.data} />;
}
