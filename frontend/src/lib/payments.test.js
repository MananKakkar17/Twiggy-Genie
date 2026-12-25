import { beforeEach, describe, expect, it, vi } from "vitest";
import { methodLabel, paymentReference, paymentsSnapshot, qrCells, readPayments, recordPayment, subscribePayments } from "./payments.js";

describe("payments", () => {
  beforeEach(() => window.localStorage.clear());

  it("starts empty and remembers a payment per user and order", () => {
    expect(readPayments("u1")).toEqual({});
    recordPayment("u1", "o1", { method: "upi", paidAt: "2026-12-25T10:00:00Z", reference: "TW1" });
    expect(readPayments("u1").o1.method).toBe("upi");
    expect(readPayments("u2")).toEqual({});
  });

  it("tells listeners when a payment is recorded", () => {
    const listener = vi.fn();
    const stop = subscribePayments(listener);
    recordPayment("u1", "o1", { method: "card" });
    stop();
    recordPayment("u1", "o2", { method: "card" });
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("gives a stable snapshot until something is paid", () => {
    const first = paymentsSnapshot("u1");
    expect(paymentsSnapshot("u1")).toBe(first);
    recordPayment("u1", "o1", { method: "upi" });
    expect(paymentsSnapshot("u1")).not.toBe(first);
    expect(paymentsSnapshot("u1").o1.method).toBe("upi");
  });

  it("survives broken stored data", () => {
    window.localStorage.setItem("twiggy.payments.u1", "not json");
    expect(readPayments("u1")).toEqual({});
  });

  it("builds a stable reference and labels", () => {
    expect(paymentReference("b62df341-aaaa-bbbb-cccc-123456789abc")).toBe("TWB62D9ABC");
    expect(methodLabel("wallet")).toBe("Wallet");
    expect(methodLabel("x")).toBe("Demo");
  });

  it("draws the same code for the same order and keeps the three corner markers", () => {
    const a = qrCells("order-1");
    expect(qrCells("order-1")).toEqual(a);
    expect(qrCells("order-2")).not.toEqual(a);
    const has = (x, y) => a.some(([cx, cy]) => cx === x && cy === y);
    expect(has(0, 0) && has(6, 6) && has(14, 0) && has(0, 14)).toBe(true);
    expect(has(1, 1)).toBe(false);
  });
});
