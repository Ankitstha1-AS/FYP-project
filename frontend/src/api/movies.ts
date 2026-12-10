import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { apiRequest } from "./client";
import type { MovieDetail, MovieListParams, MovieSummary, Page } from "./types";

export const movieKeys = {
  list: (params: MovieListParams) => ["movies", "list", params] as const,
  detail: (id: number) => ["movies", "detail", id] as const,
  genres: ["movies", "genres"] as const,
};

/** One page of the catalogue; keeps the previous page on screen while the next one loads. */
export function useMovies(params: MovieListParams) {
  return useQuery({
    queryKey: movieKeys.list(params),
    queryFn: () => apiRequest<Page<MovieSummary>>("/movies", { query: { ...params } }),
    placeholderData: keepPreviousData,
  });
}

export function useMovie(id: number) {
  return useQuery({
    queryKey: movieKeys.detail(id),
    queryFn: () => apiRequest<MovieDetail>(`/movies/${id}`),
    enabled: id > 0,
  });
}

export function useGenres() {
  return useQuery({
    queryKey: movieKeys.genres,
    queryFn: () => apiRequest<string[]>("/movies/genres"),
    staleTime: Infinity,
  });
}
