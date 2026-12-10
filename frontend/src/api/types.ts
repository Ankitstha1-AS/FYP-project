// Deviation from AGENTS.md §6.2 ("use the generated API client"): the OpenAPI generator was not
// approved as a dependency, so these types are hand-written. They mirror backend/app/schemas/*
// exactly; update them in the same change as any backend schema change.

/** Error envelope (backend/app/core/errors.py). */
export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}

/** schemas/pagination.py Page[T]. */
export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

/** schemas/auth.py RegisterRequest. */
export interface RegisterRequest {
  email: string;
  password: string;
  display_name: string;
}

/** Login form fields (sent as the OAuth2 password form, where `username` is the email). */
export interface LoginCredentials {
  email: string;
  password: string;
}

/** schemas/auth.py TokenPair. */
export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
}

/** schemas/user.py UserRead. `created_at` is an ISO 8601 UTC string. */
export interface UserRead {
  id: number;
  email: string;
  display_name: string;
  role: string;
  preferred_genres: string[];
  created_at: string;
}

/** schemas/movie.py MovieSummary. */
export interface MovieSummary {
  id: number;
  title: string;
  year: number | null;
  genres: string[];
  poster_path: string | null;
}

/** schemas/movie.py MovieDetail. */
export interface MovieDetail extends MovieSummary {
  ml_movie_id: number;
  imdb_id: string | null;
  tmdb_id: number | null;
  overview: string | null;
}

/** Query parameters of GET /movies. */
export interface MovieListParams {
  page?: number;
  page_size?: number;
  q?: string;
  genre?: string;
  year_from?: number;
  year_to?: number;
}

/** Ratings API RatingOut (score 0.5–5.0 in half steps). */
export interface RatingOut {
  movie_id: number;
  score: number;
  created_at: string;
  updated_at: string;
}

/** One item of GET /ratings. */
export interface RatedMovie {
  movie: MovieSummary;
  score: number;
  updated_at: string;
}
