import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, apiRequest } from "./client";
import type { RatingOut } from "./types";

export const ratingKeys = {
  all: ["ratings"] as const,
  detail: (movieId: number) => ["ratings", "detail", movieId] as const,
  list: ["ratings", "list"] as const,
};

/** The signed-in user's rating of a movie, or `null` when they have not rated it. */
export function useMyRating(movieId: number, enabled: boolean) {
  return useQuery({
    queryKey: ratingKeys.detail(movieId),
    queryFn: async () => {
      try {
        return await apiRequest<RatingOut>(`/ratings/${movieId}`, { auth: true });
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
    enabled,
  });
}

// Rating changes for one movie share a mutation scope, so they run one at a time and a slow
// earlier PUT can never overwrite a later one.
const ratingScope = (movieId: number) => ({ id: `rating-${movieId}` });

export function useRateMovie(movieId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    scope: ratingScope(movieId),
    mutationFn: (score: number) =>
      apiRequest<RatingOut>(`/ratings/${movieId}`, {
        method: "PUT",
        json: { score },
        auth: true,
      }),
    onSuccess: (rating) => {
      queryClient.setQueryData(ratingKeys.detail(movieId), rating);
      void queryClient.invalidateQueries({ queryKey: ratingKeys.list });
    },
  });
}

export function useDeleteRating(movieId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    scope: ratingScope(movieId),
    mutationFn: async () => {
      try {
        await apiRequest<undefined>(`/ratings/${movieId}`, { method: "DELETE", auth: true });
      } catch (error) {
        // Already gone is the outcome we wanted.
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
    },
    onSuccess: () => {
      queryClient.setQueryData(ratingKeys.detail(movieId), null);
      void queryClient.invalidateQueries({ queryKey: ratingKeys.list });
    },
  });
}
