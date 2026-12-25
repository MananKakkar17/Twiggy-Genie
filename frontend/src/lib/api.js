import { API_BASE, DEFAULT_TIMEOUT_MS } from "./config.js";

export class ApiError extends Error {
  constructor({ status = 0, code = "ERROR", message = "Something went wrong.", details = null }) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const hooks = { getToken: () => null, onUnauthorized: () => {} };

export function setAuthHooks(next) {
  hooks.getToken = next.getToken || hooks.getToken;
  hooks.onUnauthorized = next.onUnauthorized || hooks.onUnauthorized;
}

function fieldName(loc) {
  const parts = Array.isArray(loc) ? loc.filter((p) => p !== "body" && p !== "query") : [];
  return parts.length ? String(parts[parts.length - 1]).replace(/_/g, " ") : "";
}

export function describeBody(status, body) {
  if (body && typeof body === "object") {
    if (body.error && typeof body.error === "object") {
      return {
        status,
        code: body.error.code || `HTTP_${status}`,
        message: body.error.message || "The request failed.",
        details: body.error.details ?? null,
      };
    }
    if (typeof body.detail === "string") {
      return { status, code: `HTTP_${status}`, message: body.detail, details: null };
    }
    if (Array.isArray(body.detail) && body.detail.length) {
      const first = body.detail[0];
      const field = fieldName(first.loc);
      const text = String(first.msg || "Invalid value").replace(/^Value error, /, "");
      return {
        status,
        code: "INVALID_INPUT",
        message: field ? `${field[0].toUpperCase()}${field.slice(1)}: ${text}` : text,
        details: body.detail,
      };
    }
  }
  if (status === 429) {
    return { status, code: "RATE_LIMITED", message: "Too many requests. Wait a moment.", details: null };
  }
  if (status >= 500) {
    return { status, code: "SERVER_ERROR", message: "Twiggy had a problem. Try again shortly.", details: null };
  }
  return { status, code: `HTTP_${status}`, message: "The request failed.", details: null };
}

export async function toApiError(response) {
  const body = await response.json().catch(() => null);
  return new ApiError(describeBody(response.status, body));
}

export function networkError() {
  return new ApiError({
    status: 0,
    code: "NETWORK",
    message: "Can't reach Twiggy right now. Check your connection and try again.",
  });
}

function withQuery(path, params) {
  if (!params) return path;
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "" || value === false) return;
    if (Array.isArray(value)) value.forEach((item) => query.append(key, item));
    else query.append(key, String(value));
  });
  const text = query.toString();
  return text ? `${path}?${text}` : path;
}

export async function request(path, options = {}) {
  const { method = "GET", body, params, auth = true, signal, timeout = DEFAULT_TIMEOUT_MS } = options;
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = auth ? hooks.getToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException("timeout", "TimeoutError")), timeout);
  if (signal) {
    if (signal.aborted) controller.abort(signal.reason);
    else signal.addEventListener("abort", () => controller.abort(signal.reason), { once: true });
  }

  let response;
  try {
    response = await fetch(API_BASE + withQuery(path, params), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw networkError();
  } finally {
    clearTimeout(timer);
  }

  if (response.status === 204) return null;
  if (!response.ok) {
    const failure = await toApiError(response);
    if (response.status === 401 && auth && token) hooks.onUnauthorized();
    throw failure;
  }
  try {
    return await response.json();
  } catch {
    throw new ApiError({ status: response.status, code: "BAD_RESPONSE", message: "Twiggy sent an unreadable reply." });
  }
}

export const api = {
  meta: () => request("/api/meta", { auth: false }),
  signup: (body) => request("/api/auth/signup", { method: "POST", body, auth: false }),
  login: (body) => request("/api/auth/login", { method: "POST", body, auth: false }),
  logout: () => request("/api/auth/logout", { method: "POST" }),
  evalToken: (body) => request("/api/eval/token", { method: "POST", body, auth: false }),
  me: (signal) => request("/api/me", { signal }),
  saveProfile: (body) => request("/api/me/profile", { method: "PUT", body }),
  restaurants: (params, signal) => request("/api/restaurants", { params, signal }),
  menu: (id, params, signal) => request(`/api/restaurants/${encodeURIComponent(id)}/menu`, { params, signal }),
  cart: (signal) => request("/api/cart", { signal }),
  addToCart: (body) => request("/api/cart/items", { method: "POST", body }),
  setQuantity: (dishId, quantity) =>
    request(`/api/cart/items/${encodeURIComponent(dishId)}`, { method: "PATCH", body: { quantity } }),
  removeFromCart: (dishId) => request(`/api/cart/items/${encodeURIComponent(dishId)}`, { method: "DELETE" }),
  clearCart: () => request("/api/cart", { method: "DELETE" }),
  previewOrder: () => request("/api/orders/preview", { method: "POST" }),
  placeOrder: (body) => request("/api/orders", { method: "POST", body }),
  orders: (signal) => request("/api/orders", { signal }),
  order: (id, signal) => request(`/api/orders/${encodeURIComponent(id)}`, { signal }),
  cancelOrder: (id, reason) =>
    request(`/api/orders/${encodeURIComponent(id)}/cancel`, { method: "POST", body: { reason: reason || null } }),
  suggestions: (signal) => request("/api/suggestions", { signal }),
  preferences: (signal) => request("/api/me/preferences", { signal }),
  addNote: (text) => request("/api/me/preferences/notes", { method: "POST", body: { text } }),
  removeNote: (id) => request(`/api/me/preferences/notes/${encodeURIComponent(id)}`, { method: "DELETE" }),
  guardrailEvents: (signal) => request("/api/guardrails/events", { signal }),
  conversation: (id, signal) => request(`/api/chat/${encodeURIComponent(id)}`, { signal }),
  runs: (params, signal) => request("/api/agent/runs", { params, signal }),
  run: (id, signal) => request(`/api/agent/runs/${encodeURIComponent(id)}`, { signal }),
  metrics: (params, signal) => request("/api/agent/metrics", { params, signal }),
};
