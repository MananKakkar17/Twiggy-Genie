import { describe, expect, it } from "vitest";
import { inr, countdown, minutes } from "./money.js";
import { cartSignature, normalizeCart, normalizeOrder, normalizePreview } from "./normalize.js";
import { stageIndex, statusLabel } from "./orderStages.js";

describe("money", () => {
  it("formats rupees the Indian way", () => {
    expect(inr(1234567)).toBe("₹12,34,567");
    expect(inr(0)).toBe("₹0");
    expect(inr(undefined)).toBe("₹0");
    expect(inr(-50)).toBe("-₹50");
    expect(inr("189")).toBe("₹189");
  });

  it("counts down without going negative", () => {
    expect(countdown(581)).toBe("9:41");
    expect(countdown(-4)).toBe("0:00");
    expect(minutes(95)).toBe("1 h 35 min");
    expect(minutes(28)).toBe("28 min");
  });
});

describe("normalizers", () => {
  it("makes the agent's order and the REST order look the same", () => {
    const fromAgent = normalizeOrder({
      order_id: "o1",
      status: "PLACED",
      restaurant: { id: "R1", name: "A" },
      items: [],
      total: 5,
      eta_minutes: 20,
      eta_minutes_remaining: 19,
      delivering_to: "MG Road, Pune",
      history: [{ status: "PLACED", at: "t" }],
    });
    const fromRest = normalizeOrder({
      id: "o1",
      status: "PLACED",
      restaurant: { id: "R1", name: "A", city: "Pune", is_open: true },
      items: [],
      subtotal: 5,
      delivery_fee: 0,
      total: 5,
      eta_minutes: 20,
      eta_minutes_remaining: 19,
      delivery_address: { city: "Pune", locality: null, address_line: "MG Road", lat: 1, lng: 1 },
      history: [{ status: "PLACED", at: "t" }],
    });
    expect(fromAgent.id).toBe(fromRest.id);
    expect(fromAgent.address).toBe("MG Road, Pune");
    expect(fromRest.address).toBe("MG Road, Pune");
    expect(Object.keys(fromAgent).sort()).toEqual(Object.keys(fromRest).sort());
  });

  it("copes with an empty or missing cart", () => {
    expect(normalizeCart(null).items).toEqual([]);
    expect(normalizeCart({ restaurant: null, items: [], total: 0 }).item_count).toBe(0);
  });

  it("works out a preview's expiry from its seconds, not the server clock", () => {
    const p = normalizePreview({ confirmation_id: "cf", expires_in_seconds: 600, items: [], total: 1, restaurant: { id: "R", name: "n" } }, 5000);
    expect(p.expires_at_ms).toBe(5000 + 600000);
  });

  it("gives the same signature for the same lines in any order", () => {
    const a = [{ dish_id: "D1", quantity: 1 }, { dish_id: "D2", quantity: 2 }];
    expect(cartSignature(a)).toBe(cartSignature([...a].reverse()));
    expect(cartSignature(a)).not.toBe(cartSignature([{ dish_id: "D1", quantity: 2 }]));
  });
});

describe("order stages", () => {
  it("knows the five stages and a cancelled order", () => {
    expect(stageIndex("PREPARING")).toBe(2);
    expect(stageIndex("CANCELLED")).toBe(-1);
    expect(statusLabel("OUT_FOR_DELIVERY")).toBe("Out for delivery");
    expect(statusLabel("CANCELLED")).toBe("Cancelled");
  });
});
