import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { envelope, movieSummary, page, renderApp, stubFetch, type FakeRequest } from "./testUtils";

const GENRES = ["Action", "Comedy", "Drama"];

/** A catalogue of 45 movies, 20 per page; `q` and `genre` narrow it to nothing or one item. */
function catalogue(request: FakeRequest) {
  if (request.path === "/movies/genres") return { body: GENRES };
  if (request.path !== "/movies") return undefined;
  const params = request.url.searchParams;
  const pageNumber = Number(params.get("page") ?? "1");
  if (params.get("q") === "nothing") return { body: page([], 0) };
  if (params.get("q")) return { body: page([movieSummary(99, { title: "The Matrix" })], 1) };
  const first = (pageNumber - 1) * 20 + 1;
  const count = Math.min(20, 45 - first + 1);
  const items = Array.from({ length: count }, (_, i) => movieSummary(first + i));
  return { body: page(items, 45, pageNumber) };
}

function movieRequests(requests: FakeRequest[]): URLSearchParams[] {
  return requests.filter((r) => r.path === "/movies").map((r) => r.url.searchParams);
}

describe("CataloguePage", () => {
  it("shows a page of movie cards with pagination and genres", async () => {
    stubFetch(catalogue);
    renderApp("/");

    expect(screen.getByRole("status")).toHaveTextContent("Loading movies…");
    const cards = await screen.findAllByRole("listitem");
    expect(cards).toHaveLength(20);
    const first = within(cards[0]);
    expect(first.getByRole("link")).toHaveAttribute("href", "/movies/1");
    expect(first.getByRole("heading", { name: "Movie 1" })).toBeInTheDocument();
    expect(first.getByText("1991")).toBeInTheDocument();
    expect(first.getByText("Drama")).toBeInTheDocument();
    expect(screen.getByText("45 movies")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    expect(await screen.findByRole("option", { name: "Comedy" })).toBeInTheDocument();
  });

  it("debounces the search box into the URL and the request", async () => {
    const requests = stubFetch(catalogue);
    renderApp("/");
    await screen.findAllByRole("listitem");

    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "matr" } });
    fireEvent.change(screen.getByLabelText("Search"), { target: { value: "matrix" } });

    expect(await screen.findByRole("heading", { name: "The Matrix" })).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/?q=matrix");
    const searches = movieRequests(requests).filter((p) => p.has("q"));
    expect(searches.map((p) => p.get("q"))).toEqual(["matrix"]);
  });

  it("moves between pages and keeps the page in the URL", async () => {
    const requests = stubFetch(catalogue);
    renderApp("/");
    await screen.findByText("Page 1 of 3");

    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    expect(await screen.findByText("Page 2 of 3")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "Movie 21" })).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/?page=2");
    expect(movieRequests(requests).at(-1)?.get("page")).toBe("2");

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Page 3 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });

  it("reads filters from the URL and resets the page when a filter changes", async () => {
    const requests = stubFetch(catalogue);
    renderApp("/?genre=Drama&year_from=1990&page=2");

    expect(await screen.findByText("Page 2 of 3")).toBeInTheDocument();
    const first = movieRequests(requests)[0];
    expect(first.get("genre")).toBe("Drama");
    expect(first.get("year_from")).toBe("1990");
    expect(first.get("page")).toBe("2");
    expect(screen.getByLabelText("Year from")).toHaveValue(1990);
    await waitFor(() => expect(screen.getByLabelText("Genre")).toHaveValue("Drama"));

    fireEvent.change(screen.getByLabelText("Genre"), { target: { value: "Comedy" } });

    await waitFor(() =>
      expect(screen.getByTestId("location")).toHaveTextContent("/?genre=Comedy&year_from=1990"),
    );
  });

  it("shows an empty state when nothing matches", async () => {
    stubFetch(catalogue);
    renderApp("/?q=nothing");

    expect(await screen.findByText("No movies match your filters.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Clear filters" })).toHaveAttribute("href", "/");
  });

  it("shows the backend error and lets the user retry", async () => {
    stubFetch((request) =>
      request.path === "/movies"
        ? {
            status: 400,
            body: envelope("INVALID_YEAR_RANGE", "year_from must not be after year_to."),
          }
        : catalogue(request),
    );
    renderApp("/?year_from=2000&year_to=1990");

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("year_from must not be after year_to.");
    expect(within(alert).getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
