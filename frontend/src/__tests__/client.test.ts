import { describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest } from "../api/client";
import { session } from "../api/session";
import { envelope, stubFetch, USER } from "./testUtils";

function startSession(access = "old-access", refresh = "refresh-1"): void {
  session.setTokens({ access_token: access, refresh_token: refresh, token_type: "bearer" });
}

describe("apiRequest", () => {
  it("parses the error envelope into an ApiError", async () => {
    stubFetch(() => ({
      status: 400,
      body: {
        error: {
          code: "INVALID_YEAR_RANGE",
          message: "year_from must not be after year_to.",
          details: { year_from: 2000, year_to: 1990 },
        },
      },
    }));

    const error = await apiRequest("/movies").catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 400,
      code: "INVALID_YEAR_RANGE",
      message: "year_from must not be after year_to.",
      details: { year_from: 2000, year_to: 1990 },
    });
  });

  it("falls back to a generic error when the body is not an envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("<html>Bad gateway</html>", { status: 502 })),
    );

    await expect(apiRequest("/movies")).rejects.toMatchObject({ status: 502, code: "HTTP_502" });
  });

  it("reports network failures as status 0", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );

    await expect(apiRequest("/movies")).rejects.toMatchObject({
      status: 0,
      code: "NETWORK_ERROR",
    });
  });

  it("builds the query string, skipping empty values", async () => {
    const requests = stubFetch(() => ({ body: [] }));

    await apiRequest("/movies", { query: { page: 2, q: "", genre: undefined, year_from: 1990 } });

    expect(requests[0].url.pathname).toBe("/api/v1/movies");
    expect(requests[0].url.search).toBe("?page=2&year_from=1990");
  });

  it("attaches the Bearer token only to authenticated calls", async () => {
    startSession("token-123");
    const requests = stubFetch(() => ({ body: USER }));

    await apiRequest("/users/me", { auth: true });
    await apiRequest("/movies");

    expect(requests[0].headers.Authorization).toBe("Bearer token-123");
    expect(requests[1].headers.Authorization).toBeUndefined();
  });

  it("sends form bodies url-encoded and returns undefined for 204", async () => {
    const requests = stubFetch(() => ({ status: 204 }));

    const result = await apiRequest("/auth/login", {
      method: "POST",
      form: { username: "a@b.co", password: "p&ss word" },
    });

    expect(result).toBeUndefined();
    expect(requests[0].headers["Content-Type"]).toBe("application/x-www-form-urlencoded");
    expect(requests[0].body).toBe("username=a%40b.co&password=p%26ss+word");
  });

  it("refreshes once on a 401 and retries with the new access token", async () => {
    startSession("old-access", "refresh-1");
    const requests = stubFetch(({ path, headers, body }) => {
      if (path === "/auth/refresh") {
        expect(JSON.parse(body ?? "{}")).toEqual({ refresh_token: "refresh-1" });
        return {
          body: { access_token: "new-access", refresh_token: "refresh-2", token_type: "bearer" },
        };
      }
      if (headers.Authorization === "Bearer new-access") return { body: USER };
      return { status: 401, body: envelope("UNAUTHORIZED", "Token expired.") };
    });

    await expect(apiRequest("/users/me", { auth: true })).resolves.toEqual(USER);

    expect(requests.map((r) => r.path)).toEqual(["/users/me", "/auth/refresh", "/users/me"]);
    expect(session.getAccessToken()).toBe("new-access");
    expect(session.getRefreshToken()).toBe("refresh-2");
  });

  it("clears the session when the refresh is rejected", async () => {
    startSession();
    stubFetch(() => ({ status: 401, body: envelope("UNAUTHORIZED", "Invalid or expired.") }));

    await expect(apiRequest("/users/me", { auth: true })).rejects.toMatchObject({ status: 401 });

    expect(session.getAccessToken()).toBeNull();
    expect(session.getRefreshToken()).toBeNull();
  });

  it("does not refresh on a 401 from a public call", async () => {
    startSession();
    const requests = stubFetch(() => ({ status: 401, body: envelope("UNAUTHORIZED", "No.") }));

    await expect(apiRequest("/auth/login", { method: "POST" })).rejects.toMatchObject({
      status: 401,
    });

    expect(requests).toHaveLength(1);
    expect(session.getRefreshToken()).toBe("refresh-1");
  });

  it("shares one refresh between concurrent 401s (refresh tokens rotate)", async () => {
    startSession();
    const requests = stubFetch(({ path, headers }) => {
      if (path === "/auth/refresh") {
        return { body: { access_token: "new", refresh_token: "r2", token_type: "bearer" } };
      }
      if (headers.Authorization === "Bearer new") return { body: USER };
      return { status: 401, body: envelope("UNAUTHORIZED", "Expired.") };
    });

    await Promise.all([
      apiRequest("/users/me", { auth: true }),
      apiRequest("/ratings/1", { auth: true }),
    ]);

    expect(requests.filter((r) => r.path === "/auth/refresh")).toHaveLength(1);
  });
});
