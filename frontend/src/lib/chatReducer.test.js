import { describe, expect, it } from "vitest";
import { chatReducer, hasOpenPreview, initialChat, visibleBlocks } from "./chatReducer.js";

const PREVIEW = {
  confirmation_id: "cf_123",
  expires_in_seconds: 600,
  restaurant: { id: "R001", name: "Chaat Hub 1" },
  items: [{ dish_id: "D0001", name: "Mysore Masala Dosa", quantity: 2, unit_price: 343, line_total: 686 }],
  total: 686,
  eta_minutes: 28,
  budget: 500,
  warnings: [],
  acknowledgement_required: [],
  delivering_to: "Indiranagar, Bengaluru",
};

function run(events, start = initialChat, text = "order dosa") {
  let state = chatReducer(start, { type: "send", text });
  for (const event of events) state = chatReducer(state, { type: "event", event, now: 1000 });
  return state;
}

const lastTurn = (state) => state.turns[state.turns.length - 1];

describe("chatReducer", () => {
  it("adds the user line and an assistant turn that is streaming", () => {
    const state = chatReducer(initialChat, { type: "send", text: "hi" });
    expect(state.turns.map((t) => t.role)).toEqual(["user", "assistant"]);
    expect(state.running).toBe(true);
    expect(lastTurn(state).streaming).toBe(true);
  });

  it("joins streamed text and starts a new text block after a tool", () => {
    const state = run([
      { type: "text", delta: "Let me " },
      { type: "text", delta: "look." },
      { type: "tool_call", id: "c1", name: "search_restaurants", args: { query: "dosa" } },
      { type: "text", delta: "Found it." },
    ]);
    expect(lastTurn(state).blocks.map((b) => b.kind)).toEqual(["text", "tool", "text"]);
    expect(lastTurn(state).blocks[0].text).toBe("Let me look.");
  });

  it("discards half-streamed text when the model attempt is restarted", () => {
    const state = run([{ type: "text", delta: "Hal" }, { type: "text_reset" }, { type: "text", delta: "Hello" }]);
    expect(lastTurn(state).blocks).toEqual([{ kind: "text", text: "Hello" }]);
  });

  it("ignores a reset when no text is pending", () => {
    const state = run([{ type: "tool_call", id: "c1", name: "get_menu", args: {} }, { type: "text_reset" }]);
    expect(lastTurn(state).blocks).toHaveLength(1);
  });

  it("fills in the tool pill when its result arrives, including failures", () => {
    const state = run([
      { type: "tool_call", id: "c1", name: "add_to_cart", args: { dish_id: "D1" } },
      { type: "tool_result", id: "c1", name: "add_to_cart", ok: false, code: "ALLERGEN_CONFLICT", ms: 12, cached: false, summary: "no" },
    ]);
    expect(lastTurn(state).blocks[0]).toMatchObject({ phase: "error", code: "ALLERGEN_CONFLICT", ms: 12 });
  });

  it("ignores a result for a tool call it never saw", () => {
    const state = run([{ type: "tool_result", id: "zzz", ok: true, ms: 1 }]);
    expect(lastTurn(state).blocks).toEqual([]);
  });

  it("keeps the capacity-wait status until real progress arrives", () => {
    let state = run([{ type: "status", message: "Waiting about 12s for free AI capacity." }]);
    expect(state.status).toMatch(/Waiting/);
    state = chatReducer(state, { type: "event", event: { type: "text", delta: "ok" } });
    expect(state.status).toBeNull();
  });

  it("opens a preview, and hides the preview's own wording from the chat text", () => {
    const wording = "Here's your order from **Chaat Hub 1**:\n- 2 × Mysore Masala Dosa: ₹686";
    const state = run([
      { type: "tool_call", id: "c1", name: "preview_order", args: {} },
      { type: "preview", preview: PREVIEW, text: wording },
      { type: "text", delta: wording },
      { type: "done", run_id: "r1", conversation_id: "conv", status: "ok", usage: {} },
    ]);
    expect(hasOpenPreview(state)).toBe(true);
    const blocks = visibleBlocks(lastTurn(state));
    expect(blocks.map((b) => b.kind)).toEqual(["tool", "preview"]);
    expect(blocks[1].preview.expires_at_ms).toBe(1000 + 600 * 1000);
  });

  it("keeps the model's own sentence when the preview wording is glued to it", () => {
    const wording = "Here's your order from **X**.";
    const state = run([
      { type: "preview", preview: PREVIEW, text: wording },
      { type: "text", delta: "Added it.\n\n" + wording },
    ]);
    expect(visibleBlocks(lastTurn(state)).find((b) => b.kind === "text").text).toBe("Added it.");
  });

  it("shows text untouched if it does not match the preview wording exactly", () => {
    const state = run([
      { type: "preview", preview: PREVIEW, text: "Here's your order." },
      { type: "text", delta: "Something else entirely." },
    ]);
    expect(visibleBlocks(lastTurn(state)).find((b) => b.kind === "text").text).toBe("Something else entirely.");
  });

  it("a newer preview replaces an older one, and a changed cart makes it stale", () => {
    let state = run([{ type: "preview", preview: PREVIEW, text: "" }]);
    state = run([{ type: "preview", preview: { ...PREVIEW, confirmation_id: "cf_2" }, text: "" }], state, "make it 3");
    const previews = state.turns.flatMap((t) => (t.blocks || []).filter((b) => b.kind === "preview"));
    expect(previews.map((p) => p.state)).toEqual(["replaced", "open"]);
    state = chatReducer(state, {
      type: "event",
      event: { type: "cart", cart: { items: [{ dish_id: "D0001", quantity: 3 }] } },
    });
    expect(hasOpenPreview(state)).toBe(false);
  });

  it("a cart read that changes nothing leaves the preview open", () => {
    const state = run([
      { type: "preview", preview: PREVIEW, text: "" },
      { type: "cart", cart: { items: [{ dish_id: "D0001", quantity: 2 }] } },
    ]);
    expect(hasOpenPreview(state)).toBe(true);
  });

  it("a placed order closes the preview as placed; a tracked order does not", () => {
    const order = {
      order_id: "abc-123",
      status: "PLACED",
      restaurant: { id: "R001", name: "Chaat Hub 1" },
      items: [],
      total: 686,
      eta_minutes: 28,
      eta_minutes_remaining: 28,
      history: [{ status: "PLACED", at: "2026-12-24T10:00:00Z" }],
    };
    const base = run([{ type: "preview", preview: PREVIEW, text: "" }]);
    const tracked = run(
      [
        { type: "tool_call", id: "t", name: "track_order", args: {} },
        { type: "order", order },
      ],
      base,
      "where is it",
    );
    expect(hasOpenPreview(tracked)).toBe(true);
    const placed = run(
      [
        { type: "tool_call", id: "p", name: "place_order", args: {} },
        { type: "order", order },
      ],
      base,
      "yes",
    );
    expect(hasOpenPreview(placed)).toBe(false);
    const block = lastTurn(placed).blocks.find((b) => b.kind === "order");
    expect(block).toMatchObject({ placed: true, order: { id: "abc-123" } });
    const again = run(
      [
        { type: "tool_call", id: "p2", name: "place_order", args: {} },
        { type: "order", order, text: "Order placed. #abc12345" },
        { type: "text", delta: "Order placed. #abc12345" },
      ],
      base,
      "yes",
    );
    expect(visibleBlocks(lastTurn(again)).map((b) => b.kind)).toEqual(["tool", "order"]);
  });

  it("marks the open preview as waiting for a second yes when an acknowledgement is asked", () => {
    const state = run([
      { type: "preview", preview: { ...PREVIEW, acknowledgement_required: ["OVER_BUDGET"] }, text: "" },
      { type: "ack", codes: ["OVER_BUDGET"], messages: ["₹186 over budget"], text: "Before I place this" },
    ]);
    const blocks = lastTurn(state).blocks;
    expect(blocks.find((b) => b.kind === "preview").ackAsked).toBe(true);
    expect(blocks.find((b) => b.kind === "ack").codes).toEqual(["OVER_BUDGET"]);
  });

  it("an acknowledgement asked in a later turn still marks the earlier preview", () => {
    const first = run([{ type: "preview", preview: { ...PREVIEW, acknowledgement_required: ["HIGH_VALUE"] }, text: "" }]);
    const second = run([{ type: "ack", codes: ["HIGH_VALUE"], messages: ["x"], text: "t" }], first, "yes");
    const preview = second.turns.flatMap((t) => t.blocks || []).find((b) => b.kind === "preview");
    expect(preview.ackAsked).toBe(true);
    expect(preview.state).toBe("open");
  });

  it("closes the preview when the server says nothing is pending any more", () => {
    let state = run([{ type: "preview", preview: PREVIEW, text: "" }]);
    state = chatReducer(state, { type: "pending_sync", pending: true });
    expect(hasOpenPreview(state)).toBe(true);
    state = chatReducer(state, { type: "pending_sync", pending: false });
    expect(hasOpenPreview(state)).toBe(false);
  });

  it("ends the turn on done and remembers the run", () => {
    const state = run([{ type: "run_started", conversation_id: "conv-1" }, { type: "done", run_id: "r9", conversation_id: "conv-1", status: "ok", usage: { llm_calls: 2 } }]);
    expect(state.running).toBe(false);
    expect(state.conversationId).toBe("conv-1");
    expect(lastTurn(state)).toMatchObject({ streaming: false, runId: "r9", usage: { llm_calls: 2 } });
  });

  it("a dropped connection ends the turn with an error block and unlocks the box", () => {
    let state = run([{ type: "text", delta: "Partial" }]);
    state = chatReducer(state, { type: "failed", message: "The connection closed.", code: "STREAM_INTERRUPTED" });
    expect(state.running).toBe(false);
    expect(lastTurn(state).streaming).toBe(false);
    expect(lastTurn(state).blocks.at(-1)).toMatchObject({ kind: "error" });
  });

  it("rebuilds an old conversation from the server's messages", () => {
    const state = chatReducer(initialChat, {
      type: "hydrate",
      conversationId: "c",
      messages: [
        { role: "user", content: "hi" },
        { role: "assistant", content: "hello" },
      ],
    });
    expect(state.turns).toHaveLength(2);
    expect(state.conversationId).toBe("c");
    const next = chatReducer(state, { type: "send", text: "more" });
    expect(new Set(next.turns.map((t) => t.id)).size).toBe(4);
  });

  it("ignores event types it does not know", () => {
    const state = run([{ type: "from_the_future", x: 1 }]);
    expect(lastTurn(state).blocks).toEqual([]);
  });

  it("pushes a tracking line when a tracked order changes status", () => {
    const order = { id: "o1", status: "PLACED" };
    let state = run([{ type: "order", order: { order_id: "o1", status: "PLACED", restaurant: { id: "R001", name: "A" }, items: [], total: 100, history: [] } }, { type: "done" }]);
    expect(state.tracked.o1).toBe("PLACED");
    state = chatReducer(state, { type: "order_update", order, now: 5 });
    expect(state.turns.some((t) => t.kind === "tracking")).toBe(false);
    state = chatReducer(state, { type: "order_update", order: { ...order, status: "ACCEPTED" }, now: 6 });
    state = chatReducer(state, { type: "order_update", order: { ...order, status: "ACCEPTED" }, now: 7 });
    state = chatReducer(state, { type: "order_update", order: { ...order, status: "PREPARING" }, now: 8 });
    const tracking = state.turns.filter((t) => t.kind === "tracking");
    expect(tracking).toHaveLength(1);
    expect(tracking[0].blocks.map((b) => b.status)).toEqual(["ACCEPTED", "PREPARING"]);
    expect(tracking[0].role).toBe("assistant");
  });

  it("treats the first status of an order it did not place as a baseline", () => {
    let state = chatReducer(initialChat, { type: "order_update", order: { id: "o9", status: "PREPARING" }, now: 1 });
    expect(state.turns).toHaveLength(0);
    state = chatReducer(state, { type: "order_update", order: { id: "o9", status: "OUT_FOR_DELIVERY" }, now: 2 });
    expect(state.turns[0].blocks[0].label).toBe("Out for delivery");
  });

  it("holds updates until the running reply is finished so they never land in its turn", () => {
    let state = run([{ type: "order", order: { order_id: "o2", status: "PLACED", restaurant: { id: "R001", name: "A" }, items: [], total: 100, history: [] } }]);
    state = chatReducer(state, { type: "order_update", order: { id: "o2", status: "ACCEPTED" }, now: 3 });
    expect(state.turns.filter((t) => t.kind === "tracking")).toHaveLength(0);
    state = chatReducer(state, { type: "event", event: { type: "text", delta: "still talking" }, now: 4 });
    expect(lastTurn(state).blocks.at(-1).text).toBe("still talking");
    state = chatReducer(state, { type: "event", event: { type: "done" }, now: 5 });
    expect(lastTurn(state).kind).toBe("tracking");
    expect(state.queued).toEqual([]);
  });

  it("says the order is placed only once it is paid, then continues with status updates", () => {
    let state = chatReducer(initialChat, { type: "order_paid", order: { id: "o5", status: "PLACED" }, now: 1 });
    const line = state.turns[0].blocks[0];
    expect(state.turns[0].kind).toBe("tracking");
    expect(line.label).toBe("Order placed");
    expect(line.text).toMatch(/Payment received/);
    state = chatReducer(state, { type: "order_update", order: { id: "o5", status: "PLACED" }, now: 2 });
    expect(state.turns[0].blocks).toHaveLength(1);
    state = chatReducer(state, { type: "order_update", order: { id: "o5", status: "ACCEPTED" }, now: 3 });
    expect(state.turns[0].blocks.map((b) => b.label)).toEqual(["Order placed", "Accepted"]);
  });

  it("queues the payment line while a reply is running", () => {
    let state = run([{ type: "text", delta: "hello" }]);
    state = chatReducer(state, { type: "order_paid", order: { id: "o6", status: "PLACED" }, now: 2 });
    expect(state.turns.filter((t) => t.kind === "tracking")).toHaveLength(0);
    state = chatReducer(state, { type: "event", event: { type: "done" }, now: 3 });
    expect(lastTurn(state).blocks[0].label).toBe("Order placed");
  });
});
