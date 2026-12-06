import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "../App";

describe("App", () => {
  it("shows the app name and the TMDB notice", () => {
    render(<App />);

    expect(screen.getByRole("heading", { name: "CineMatch" })).toBeInTheDocument();
    expect(screen.getByText(/not endorsed or certified by TMDB/)).toBeInTheDocument();
  });
});
