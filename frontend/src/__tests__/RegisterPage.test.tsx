import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { envelope, page, renderApp, stubFetch, TOKENS, USER } from "./testUtils";

function fill(fields: { name?: string; email?: string; password?: string }): void {
  if (fields.name !== undefined) {
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: fields.name } });
  }
  if (fields.email !== undefined) {
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: fields.email } });
  }
  if (fields.password !== undefined) {
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: fields.password } });
  }
}

function submit(): void {
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
}

describe("RegisterPage", () => {
  it("applies the backend's rules before sending anything", async () => {
    const requests = stubFetch(() => undefined);
    renderApp("/register");

    fill({ name: "   ", email: "ada@", password: "short" });
    submit();

    expect(await screen.findByText("Enter a display name.")).toBeInTheDocument();
    expect(screen.getByText(/Enter a valid email address/)).toBeInTheDocument();
    expect(screen.getByText("Password must be at least 8 characters.")).toBeInTheDocument();

    fill({ name: "Ada", email: "ada@example.com", password: "x".repeat(129) });
    submit();
    expect(await screen.findByText("Password must be at most 128 characters.")).toBeInTheDocument();
    expect(requests).toHaveLength(0);
  });

  it("creates the account, signs in and goes to the catalogue", async () => {
    const requests = stubFetch(({ method, path }) => {
      if (method === "POST" && path === "/auth/register") return { status: 201, body: USER };
      if (method === "POST" && path === "/auth/login") return { body: TOKENS };
      if (path === "/users/me") return { body: USER };
      if (path === "/movies") return { body: page([]) };
      if (path === "/movies/genres") return { body: [] };
      return undefined;
    });
    renderApp("/register");

    fill({ name: " Ada ", email: "ada@example.com", password: "correct horse" });
    submit();

    expect(await screen.findByRole("heading", { name: "Browse movies" })).toBeInTheDocument();
    expect(screen.getByText("Ada")).toBeInTheDocument();
    const register = requests.find((r) => r.path === "/auth/register");
    expect(JSON.parse(register?.body ?? "{}")).toEqual({
      email: "ada@example.com",
      password: "correct horse",
      display_name: "Ada",
    });
  });

  it("sends the user to sign in if the automatic sign-in fails", async () => {
    stubFetch(({ path }) => {
      if (path === "/auth/register") return { status: 201, body: USER };
      if (path === "/auth/login") {
        return { status: 429, body: envelope("RATE_LIMITED", "Too many requests.") };
      }
      return undefined;
    });
    renderApp("/register");

    fill({ name: "Ada", email: "ada@example.com", password: "correct horse" });
    submit();

    expect(await screen.findByText("Account created. Please sign in.")).toBeInTheDocument();
    expect(screen.getByTestId("location")).toHaveTextContent("/login");
  });

  it("shows the backend message when the email is taken", async () => {
    stubFetch(() => ({
      status: 409,
      body: envelope("CONFLICT", "An account with this email already exists."),
    }));
    renderApp("/register");

    fill({ name: "Ada", email: "ada@example.com", password: "correct horse" });
    submit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An account with this email already exists.",
    );
  });
});
