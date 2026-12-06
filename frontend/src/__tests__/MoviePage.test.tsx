import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { RatingOut } from "../api/types";
import {
  authHandler,
  combine,
  envelope,
  MOVIE,
  rememberSession,
  renderApp,
  stubFetch,
  TOKENS,
  type FakeHandler,
} from "./testUtils";

const movieHandler: FakeHandler = ({ path }) =>
  path === "/movies/1" ? { body: MOVIE } : undefined;

function ratingOut(score: number): RatingOut {
  return {
    movie_id: 1,
    score,
    created_at: "2026-12-05T10:00:00Z",
    updated_at: "2026-12-05T10:00:00Z",
  };
}

describe("MoviePage", () => {
  it("shows the movie details and an IMDb link", async () => {
    stubFetch(movieHandler);
    renderApp("/movies/1");

    expect(await screen.findByRole("heading", { name: "Toy Story" })).toBeInTheDocument();
    expect(screen.getByText("1995 · Animation, Comedy")).toBeInTheDocument();
    expect(screen.getByText(MOVIE.overview ?? "")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View on IMDb/ })).toHaveAttribute(
      "href",
      "https://www.imdb.com/title/tt0114709/",
    );
  });

  it("says when there is no overview and hides the IMDb link without an id", async () => {
    stubFetch(({ path }) =>
      path === "/movies/1" ? { body: { ...MOVIE, overview: null, imdb_id: null } } : undefined,
    );
    renderApp("/movies/1");

    expect(await screen.findByText("No overview yet.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /IMDb/ })).not.toBeInTheDocument();
  });

  it("shows not found for an unknown movie", async () => {
    stubFetch(() => ({ status: 404, body: envelope("NOT_FOUND", "Movie not found.") }));
    renderApp("/movies/999");

    expect(await screen.findByRole("heading", { name: "Movie not found" })).toBeInTheDocument();
  });

  it("asks signed-out visitors to sign in before rating", async () => {
    const requests = stubFetch(movieHandler);
    renderApp("/movies/1");

    await screen.findByRole("heading", { name: "Toy Story" });
    expect(screen.getByText(/to rate this movie/)).toBeInTheDocument();
    expect(screen.queryByRole("radiogroup")).not.toBeInTheDocument();
    expect(requests.some((r) => r.path.startsWith("/ratings"))).toBe(false);

    const panel = screen.getByRole("region", { name: "Your rating" });
    fireEvent.click(within(panel).getByRole("link", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("rates the movie with a PUT and shows the saved score", async () => {
    rememberSession();
    const requests = stubFetch(
      combine(authHandler, movieHandler, ({ method, path, body }) => {
        if (path !== "/ratings/1") return undefined;
        if (method === "GET") return { status: 404, body: envelope("NOT_FOUND", "Not rated.") };
        if (method === "PUT") {
          const { score } = JSON.parse(body ?? "{}") as { score: number };
          return { status: 201, body: ratingOut(score) };
        }
        return undefined;
      }),
    );
    renderApp("/movies/1");

    expect(await screen.findByText("Not rated yet")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: "Rate 4.5 out of 5" }));

    expect(await screen.findByText("Your rating: 4.5 out of 5")).toBeInTheDocument();
    const put = requests.find((r) => r.method === "PUT");
    expect(put?.path).toBe("/ratings/1");
    expect(JSON.parse(put?.body ?? "{}")).toEqual({ score: 4.5 });
    expect(put?.headers.Authorization).toBe(`Bearer ${TOKENS.access_token}`);
    expect(screen.getByRole("radio", { name: "Rate 4.5 out of 5" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
  });

  it("clears an existing rating with a DELETE", async () => {
    rememberSession();
    const requests = stubFetch(
      combine(authHandler, movieHandler, ({ method, path }) => {
        if (path !== "/ratings/1") return undefined;
        if (method === "GET") return { body: ratingOut(3.5) };
        if (method === "DELETE") return { status: 204 };
        return undefined;
      }),
    );
    renderApp("/movies/1");

    expect(await screen.findByText("Your rating: 3.5 out of 5")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Rate 3.5 out of 5" })).toHaveAttribute(
      "aria-checked",
      "true",
    );

    fireEvent.click(screen.getByRole("button", { name: "Clear rating" }));

    expect(await screen.findByText("Not rated yet")).toBeInTheDocument();
    expect(requests.some((r) => r.method === "DELETE" && r.path === "/ratings/1")).toBe(true);
    expect(screen.queryByRole("button", { name: "Clear rating" })).not.toBeInTheDocument();
  });

  it("shows an error and keeps the old score when saving fails", async () => {
    rememberSession();
    stubFetch(
      combine(authHandler, movieHandler, ({ method, path }) => {
        if (path !== "/ratings/1") return undefined;
        if (method === "GET") return { body: ratingOut(2) };
        return { status: 500, body: envelope("INTERNAL_ERROR", "Something went wrong.") };
      }),
    );
    renderApp("/movies/1");

    await screen.findByText("Your rating: 2 out of 5");
    fireEvent.click(screen.getByRole("radio", { name: "Rate 5 out of 5" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not save your rating: Something went wrong.",
    );
    expect(screen.getByText("Your rating: 2 out of 5")).toBeInTheDocument();
  });
});
