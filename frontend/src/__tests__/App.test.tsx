import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "../App";
import { page, stubFetch } from "./testUtils";

describe("App", () => {
  it("shows the app name, the catalogue and the TMDB notice", async () => {
    stubFetch(({ path }) => {
      if (path === "/movies") return { body: page([]) };
      if (path === "/movies/genres") return { body: [] };
      return undefined;
    });
    render(<App />);

    expect(screen.getByRole("link", { name: "CineMatch" })).toHaveAttribute("href", "/");
    expect(await screen.findByRole("heading", { name: "Browse movies" })).toBeInTheDocument();
    expect(
      screen.getByText("This product uses the TMDB API but is not endorsed or certified by TMDB."),
    ).toBeInTheDocument();
  });
});
