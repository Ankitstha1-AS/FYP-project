import type { TokenPair } from "./types";

// shortcut: refresh token in localStorage is XSS-readable; move to an httpOnly cookie before production
const REFRESH_TOKEN_KEY = "cinematch.refresh_token";

/** Access token lives only in memory, so a reload needs a refresh to get a new one. */
let accessToken: string | null = null;
const listeners = new Set<() => void>();

function notify(): void {
  listeners.forEach((listener) => listener());
}

/** Token storage shared by the API client and the AuthProvider. */
export const session = {
  getAccessToken(): string | null {
    return accessToken;
  },

  getRefreshToken(): string | null {
    return localStorage.getItem(REFRESH_TOKEN_KEY);
  },

  setTokens(pair: TokenPair): void {
    accessToken = pair.access_token;
    localStorage.setItem(REFRESH_TOKEN_KEY, pair.refresh_token);
    notify();
  },

  clear(): void {
    accessToken = null;
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    notify();
  },

  /** Call `listener` whenever tokens change; returns the unsubscribe function. */
  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
};
