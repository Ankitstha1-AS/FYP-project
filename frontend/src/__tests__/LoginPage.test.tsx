import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  combine,
  envelope,
  movieSummary,
  page,
  renderApp,
  stubFetch,
  TOKENS,
  USER,
  type FakeHandler,
} from "./testUtils";

const catalogueHandler: FakeHandler = ({ path }) => {
  if (path === "/movies") return { body: page([movieSummary(1)]) };
  if (path === "/movies/genres") return { body: ["Drama"] };
  return undefined;
};

function fillAndSubmit(email: string, password: string): void {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: email } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("LoginPage", () => {
  it("validates the fields before sending anything", async () => {
    const requests = stubFetch(() => undefined);
    renderApp("/login");

    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Enter your email address.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");

    fillAndSubmit("not-an-email", "secret123");
    expect(await screen.findByText(/Enter a valid email address/)).toBeInTheDocument();
    expect(requests).toHaveLength(0);
  });

  it("signs in with the OAuth2 form and returns to the page that asked", async () => {
    const requests = stubFetch(
      combine(({ method, path }) => {
        if (method === "POST" && path === "/auth/login") return { body: TOKENS };
        if (path === "/users/me") return { body: USER };
        if (path === "/movies/7") return { status: 404, body: envelope("NOT_FOUND", "Nope.") };
        return undefined;
      }, catalogueHandler),
    );
    renderApp({ pathname: "/login", state: { from: "/movies/7" } });

    fillAndSubmit(" Ada@Example.com ", "correct horse");

    expect(await screen.findByRole("heading", { name: "Movie not found" })).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/movies/7");
    expect(screen.getByText("Ada")).toBeInTheDocument();
    const login = requests.find((r) => r.path === "/auth/login");
    expect(login?.headers["Content-Type"]).toBe("application/x-www-form-urlencoded");
    expect(new URLSearchParams(login?.body ?? "").get("username")).toBe("Ada@Example.com");
    expect(new URLSearchParams(login?.body ?? "").get("password")).toBe("correct horse");
    const me = requests.find((r) => r.path === "/users/me");
    expect(me?.headers.Authorization).toBe(`Bearer ${TOKENS.access_token}`);
  });

  it("goes to the catalogue by default", async () => {
    stubFetch(
      combine(({ path }) => {
        if (path === "/auth/login") return { body: TOKENS };
        if (path === "/users/me") return { body: USER };
        return undefined;
      }, catalogueHandler),
    );
    renderApp("/login");

    fillAndSubmit("ada@example.com", "correct horse");

    expect(await screen.findByRole("heading", { name: "Browse movies" })).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent(/^\/$/);
    expect(screen.getByRole("button", { name: "Log out" })).toBeInTheDocument();
  });

  it("shows the backend message for bad credentials", async () => {
    stubFetch(() => ({
      status: 401,
      body: envelope("UNAUTHORIZED", "Incorrect email or password."),
    }));
    renderApp("/login");

    fillAndSubmit("ada@example.com", "wrong password");

    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(screen.getByTestId("location")).toHaveTextContent("/login");
  });

  it("shows the rate-limit message", async () => {
    stubFetch(() => ({
      status: 429,
      body: envelope("RATE_LIMITED", "Too many requests. Try again in 42 seconds."),
    }));
    renderApp("/login");

    fillAndSubmit("ada@example.com", "whatever1");

    expect(await screen.findByRole("alert")).toHaveTextContent("Try again in 42 seconds.");
  });
});
