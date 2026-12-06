import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter, useLocation, type InitialEntry } from "react-router-dom";
import { vi } from "vitest";

import type { MovieDetail, MovieSummary, Page, TokenPair, UserRead } from "../api/types";
import { AuthProvider } from "../features/auth/AuthProvider";
import { AppRoutes } from "../routes";

export interface FakeRequest {
  method: string;
  /** Path below /api/v1, e.g. "/movies". */
  path: string;
  url: URL;
  body: string | null;
  headers: Record<string, string>;
}

export interface FakeResponse {
  status?: number;
  body?: unknown;
}

export type FakeHandler = (request: FakeRequest) => FakeResponse | undefined;

export function envelope(code: string, message: string): { error: object } {
  return { error: { code, message, details: {} } };
}

/** Replace `fetch` with `handler`; unhandled requests get a 404 envelope. */
export function stubFetch(handler: FakeHandler): FakeRequest[] {
  const requests: FakeRequest[] = [];
  const fakeFetch = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const request: FakeRequest = {
      method: init?.method ?? "GET",
      path: url.pathname.replace(/^\/api\/v1/, ""),
      url,
      body: typeof init?.body === "string" ? init.body : null,
      headers: (init?.headers ?? {}) as Record<string, string>,
    };
    requests.push(request);
    const result = handler(request) ?? {
      status: 404,
      body: envelope("NOT_FOUND", `No fake for ${request.method} ${request.path}`),
    };
    const status = result.status ?? 200;
    const body = status === 204 || result.body === undefined ? null : JSON.stringify(result.body);
    return new Response(body, { status, headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fakeFetch);
  return requests;
}

export const USER: UserRead = {
  id: 1,
  email: "ada@example.com",
  display_name: "Ada",
  role: "viewer",
  preferred_genres: [],
  created_at: "2026-12-01T10:00:00Z",
};

export const TOKENS: TokenPair = {
  access_token: "access-1",
  refresh_token: "refresh-2",
  token_type: "bearer",
};

export function movieSummary(id: number, overrides: Partial<MovieSummary> = {}): MovieSummary {
  return {
    id,
    title: `Movie ${id}`,
    year: 1990 + id,
    genres: ["Drama"],
    poster_path: null,
    ...overrides,
  };
}

export const MOVIE: MovieDetail = {
  id: 1,
  title: "Toy Story",
  year: 1995,
  genres: ["Animation", "Comedy"],
  poster_path: null,
  ml_movie_id: 1,
  imdb_id: "tt0114709",
  tmdb_id: 862,
  overview: "A cowboy doll is threatened by a new spaceman toy.",
};

export function page<T>(items: T[], total = items.length, pageNumber = 1): Page<T> {
  return { items, total, page: pageNumber, page_size: 20 };
}

/** Pretend a previous visit left a refresh token, so the AuthProvider restores the session. */
export function rememberSession(): void {
  localStorage.setItem("cinematch.refresh_token", "refresh-1");
}

/** Answers session restore (/auth/refresh) and /users/me. */
export const authHandler: FakeHandler = ({ method, path }) => {
  if (method === "POST" && path === "/auth/refresh") return { body: TOKENS };
  if (method === "GET" && path === "/users/me") return { body: USER };
  return undefined;
};

/** Try each handler in turn. */
export function combine(...handlers: FakeHandler[]): FakeHandler {
  return (request) => {
    for (const handler of handlers) {
      const result = handler(request);
      if (result) return result;
    }
    return undefined;
  };
}

function LocationProbe(): JSX.Element {
  const location = useLocation();
  return <div data-testid="location">{location.pathname + location.search}</div>;
}

/** Render the whole app (routes, layout, auth) at `entry`. */
export function renderApp(entry: InitialEntry = "/") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[entry]}>
          <AppRoutes />
          <LocationProbe />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}
