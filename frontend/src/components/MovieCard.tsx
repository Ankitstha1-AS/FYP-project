import { Link } from "react-router-dom";

import type { MovieSummary } from "../api/types";
import { Poster } from "./Poster";

interface MovieCardProps {
  movie: MovieSummary;
}

export function MovieCard({ movie }: MovieCardProps): JSX.Element {
  return (
    <Link
      to={`/movies/${movie.id}`}
      className="group flex flex-col gap-2 rounded-lg p-2 hover:bg-slate-900 focus-visible:outline-2 focus-visible:outline-amber-400"
    >
      <Poster title={movie.title} posterPath={movie.poster_path} />
      <div>
        <h2 className="font-semibold text-slate-100 group-hover:text-amber-300">{movie.title}</h2>
        <p className="text-sm text-slate-300">{movie.year ?? "Year unknown"}</p>
        {movie.genres.length > 0 && (
          <p className="text-xs text-slate-400">{movie.genres.join(" · ")}</p>
        )}
      </div>
    </Link>
  );
}
