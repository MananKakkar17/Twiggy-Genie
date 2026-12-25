import { readStored, writeStored } from "./storage.js";

export const METHODS = [
  { key: "upi", label: "UPI" },
  { key: "card", label: "Card" },
  { key: "wallet", label: "Wallet" },
];

const listeners = new Set();

function key(userId) {
  return `payments.${userId}`;
}

export function readPayments(userId) {
  const value = readStored(key(userId), {});
  return value && typeof value === "object" ? value : {};
}

const snapshots = new Map();

function rawPayments(userId) {
  try {
    return window.localStorage.getItem(`twiggy.${key(userId)}`);
  } catch {
    return null;
  }
}

export function paymentsSnapshot(userId) {
  const raw = rawPayments(userId);
  const known = snapshots.get(userId);
  if (known && known.raw === raw) return known.value;
  const value = readPayments(userId);
  snapshots.set(userId, { raw, value });
  return value;
}

export function recordPayment(userId, orderId, entry) {
  const next = { ...readPayments(userId), [orderId]: entry };
  writeStored(key(userId), next);
  listeners.forEach((listener) => listener());
  return next;
}

export function subscribePayments(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function paymentReference(orderId) {
  const compact = String(orderId || "").replace(/-/g, "").toUpperCase();
  return `TW${compact.slice(0, 4)}${compact.slice(-4)}`;
}

export function methodLabel(method) {
  return METHODS.find((m) => m.key === method)?.label || "Demo";
}

export function qrCells(seed, size = 21) {
  let state = 0;
  for (const char of String(seed)) state = (state * 31 + char.charCodeAt(0)) >>> 0;
  const next = () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
  const finder = (x, y) => {
    const inBox = (ox, oy) => x >= ox && x < ox + 7 && y >= oy && y < oy + 7;
    const edge = (ox, oy) => {
      const dx = x - ox;
      const dy = y - oy;
      const ring = dx === 0 || dx === 6 || dy === 0 || dy === 6;
      const core = dx >= 2 && dx <= 4 && dy >= 2 && dy <= 4;
      return ring || core;
    };
    for (const [ox, oy] of [
      [0, 0],
      [size - 7, 0],
      [0, size - 7],
    ]) {
      if (inBox(ox, oy)) return edge(ox, oy);
    }
    const quiet = (ox, oy) => x >= ox - 1 && x <= ox + 7 && y >= oy - 1 && y <= oy + 7;
    return quiet(0, 0) || quiet(size - 7, 0) || quiet(0, size - 7) ? false : null;
  };
  const cells = [];
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const fixed = finder(x, y);
      const on = fixed === null ? next() > 0.52 : fixed;
      if (on) cells.push([x, y]);
    }
  }
  return cells;
}
