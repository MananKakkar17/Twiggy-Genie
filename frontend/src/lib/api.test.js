import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, describeBody, request, setAuthHooks } from "./api.js";

afterEach(() => {
  vi.restoreAllMocks();
  setAuthHooks({ getToken: () => null, onUnauthorized: () => {} });
});

describe("describeBody", () => {
  it("reads the commerce error shape", () => {
    expect(describeBody(409, { error: { code: "RESTAURANT_CLOSED", message: "Closed.", details: { id: "R1" } } })).toEqual({
      status: 409,
      code: "RESTAURANT_CLOSED",
      message: "Closed.",
      details: { id: "R1" },
    });
  });

  it("reads a plain detail string from auth routes", () => {
    expect(describeBody(401, { detail: "Invalid email or password" })).toMatchObject({
      code: "HTTP_401",
      message: "Invalid email or password",
    });
  });

  it("turns a validation list into one readable sentence", () => {
    const out = describeBody(422, {
      detail: [{ loc: ["body", "password"], msg: "String should have at least 8 characters" }],
    });
    expect(out.code).toBe("INVALID_INPUT");
    expect(out.message).toBe("Password: String should have at least 8 characters");
  });

  it("strips pydantic's value error prefix and names nested fields", () => {
    const out = describeBody(422, {
      detail: [{ loc: ["body", "profile", "lat"], msg: "Value error, Address is too far from the centre of Pune" }],
    });
    expect(out.message).toBe("Lat: Address is too far from the centre of Pune");
  });

  it("has useful fallbacks for rate limits, server errors and junk bodies", () => {
    expect(describeBody(429, null).code).toBe("RATE_LIMITED");
    expect(describeBody(503, "<html>").message).toMatch(/try again/i);
    expect(describeBody(404, {}).code).toBe("HTTP_404");
  });
});

describe("request", () => {
  it("sends the bearer token and parses json", async () => {
    setAuthHooks({ getToken: () => "tok" });
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response('{"ok":true}', { status: 200 }));
    expect(await request("/api/me")).toEqual({ ok: true });
    expect(spy.mock.calls[0][1].headers.Authorization).toBe("Bearer tok");
  });

  it("drops empty query values and repeats array values", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    await request("/api/restaurants", { params: { q: "", cuisine: ["A", "B"], veg_only: false, limit: 5, open_only: true } });
    expect(spy.mock.calls[0][0]).toBe("/api/restaurants?cuisine=A&cuisine=B&limit=5&open_only=true");
  });

  it("calls the unauthorized hook on a 401 that had a token, but not for sign-in", async () => {
    const onUnauthorized = vi.fn();
    setAuthHooks({ getToken: () => "tok", onUnauthorized });
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response('{"detail":"Not signed in"}', { status: 401 }));
    await expect(request("/api/me")).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
    await expect(request("/api/auth/login", { method: "POST", body: {}, auth: false })).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it("says so when the network is down", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(request("/api/me")).rejects.toMatchObject({ code: "NETWORK", status: 0 });
  });

  it("gives up after the timeout", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(
      (_url, init) =>
        new Promise((_resolve, reject) => {
          init.signal.addEventListener("abort", () => reject(new DOMException("timeout", "TimeoutError")));
        }),
    );
    await expect(request("/api/me", { timeout: 20 })).rejects.toMatchObject({ code: "NETWORK" });
  });

  it("returns null for 204 and rejects non-json success bodies cleanly", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response(null, { status: 204 }));
    expect(await request("/api/auth/logout", { method: "POST" })).toBeNull();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("<html>", { status: 200 }));
    await expect(request("/api/me")).rejects.toMatchObject({ code: "BAD_RESPONSE" });
  });
});
