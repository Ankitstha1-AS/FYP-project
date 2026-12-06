import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiRequest } from "./client";
import { session } from "./session";
import type { LoginCredentials, RegisterRequest, TokenPair, UserRead } from "./types";

export const meKey = ["me"] as const;

function fetchMe(): Promise<UserRead> {
  return apiRequest<UserRead>("/users/me", { auth: true });
}

export function useMe(enabled: boolean) {
  return useQuery({ queryKey: meKey, queryFn: fetchMe, enabled, staleTime: Infinity });
}

/** Sign in, store the tokens and load the profile. Resolves with the user. */
export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ email, password }: LoginCredentials) => {
      const pair = await apiRequest<TokenPair>("/auth/login", {
        method: "POST",
        form: { username: email, password },
      });
      session.setTokens(pair);
      return queryClient.fetchQuery({ queryKey: meKey, queryFn: fetchMe });
    },
  });
}

export function useRegister() {
  return useMutation({
    mutationFn: (body: RegisterRequest) =>
      apiRequest<UserRead>("/auth/register", { method: "POST", json: body }),
  });
}

/** Revoke the refresh token server-side (best effort) and forget the session locally. */
export function useLogout() {
  return useMutation({
    mutationFn: async () => {
      const refreshToken = session.getRefreshToken();
      try {
        if (refreshToken) {
          await apiRequest<undefined>("/auth/logout", {
            method: "POST",
            json: { refresh_token: refreshToken },
          });
        }
      } catch {
        // Signing out locally must work even if the server is unreachable or rate limited.
      } finally {
        session.clear();
      }
    },
  });
}
