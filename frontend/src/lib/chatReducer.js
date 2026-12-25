import { cartSignature, normalizeOrder, normalizePreview } from "./normalize.js";
import { UPDATE_TEXT, statusLabel } from "./orderStages.js";

export const initialChat = {
  conversationId: null,
  turns: [],
  running: false,
  status: null,
  nextId: 1,
  tracked: {},
  queued: [],
};

function lastIndex(blocks, test) {
  for (let i = blocks.length - 1; i >= 0; i -= 1) if (test(blocks[i])) return i;
  return -1;
}

function updateAssistant(state, change) {
  const index = lastIndex(state.turns, (turn) => turn.role === "assistant");
  if (index === -1) return state;
  const turns = state.turns.slice();
  turns[index] = change(turns[index]);
  return { ...state, turns };
}

const PAID_LINE = { label: "Order placed", text: "Payment received. Your order is placed and the restaurant has it." };

function addTracking(state, order, at, paidNow = false) {
  const line = paidNow
    ? { kind: "update", status: order.status, ...PAID_LINE, at }
    : { kind: "update", status: order.status, label: statusLabel(order.status), text: UPDATE_TEXT[order.status] || "", at };
  const index = state.turns.findIndex((t) => t.kind === "tracking" && t.orderId === order.id);
  if (index === -1) {
    const turn = { id: state.nextId, role: "assistant", kind: "tracking", orderId: order.id, blocks: [line], llm: [], streaming: false };
    return { ...state, turns: [...state.turns, turn], nextId: state.nextId + 1 };
  }
  const turns = state.turns.slice();
  turns[index] = { ...turns[index], blocks: [...turns[index].blocks, line] };
  return { ...state, turns };
}

function trackOrder(state, order, now) {
  const before = state.tracked[order.id];
  const next = { ...state, tracked: { ...state.tracked, [order.id]: order.status } };
  if (before === undefined || before === order.status) return next;
  if (state.running) return { ...next, queued: [...state.queued, { order, at: now }] };
  return addTracking(next, order, now);
}

function payOrder(state, order, now) {
  const next = { ...state, tracked: { ...state.tracked, [order.id]: order.status } };
  if (state.running) return { ...next, queued: [...state.queued, { order, at: now, paidNow: true }] };
  return addTracking(next, order, now, true);
}

function flushTracking(state) {
  return state.queued.reduce((acc, item) => addTracking(acc, item.order, item.at, item.paidNow), { ...state, queued: [] });
}

function markOpenPreviews(state, patch) {
  return {
    ...state,
    turns: state.turns.map((turn) =>
      turn.role !== "assistant"
        ? turn
        : { ...turn, blocks: turn.blocks.map((b) => (b.kind === "preview" && b.state === "open" ? { ...b, ...patch } : b)) },
    ),
  };
}

function closeOpenPreviews(state, to, skip = null) {
  return {
    ...state,
    turns: state.turns.map((turn) => {
      if (turn.role !== "assistant") return turn;
      if (!turn.blocks.some((b) => b.kind === "preview" && b.state === "open" && b !== skip)) return turn;
      return {
        ...turn,
        blocks: turn.blocks.map((b) =>
          b.kind === "preview" && b.state === "open" && b !== skip ? { ...b, state: to } : b,
        ),
      };
    }),
  };
}

export function findOpenPreview(state) {
  for (let t = state.turns.length - 1; t >= 0; t -= 1) {
    const turn = state.turns[t];
    if (turn.role !== "assistant") continue;
    const found = lastIndex(turn.blocks, (b) => b.kind === "preview" && b.state === "open");
    if (found !== -1) return turn.blocks[found];
  }
  return null;
}

export function hasOpenPreview(state) {
  return findOpenPreview(state) !== null;
}

function applyEvent(state, event, now) {
  switch (event.type) {
    case "run_started":
      return { ...state, conversationId: event.conversation_id || state.conversationId };
    case "status":
      return { ...state, status: event.message || null };
    case "text": {
      const next = { ...state, status: null };
      return updateAssistant(next, (turn) => {
        const blocks = turn.blocks.slice();
        const last = blocks[blocks.length - 1];
        if (last && last.kind === "text") blocks[blocks.length - 1] = { ...last, text: last.text + event.delta };
        else blocks.push({ kind: "text", text: event.delta });
        return { ...turn, blocks };
      });
    }
    case "text_reset":
      return updateAssistant(state, (turn) => {
        const last = turn.blocks[turn.blocks.length - 1];
        return last && last.kind === "text" ? { ...turn, blocks: turn.blocks.slice(0, -1) } : turn;
      });
    case "tool_call":
      return updateAssistant({ ...state, status: null }, (turn) => ({
        ...turn,
        blocks: [
          ...turn.blocks,
          { kind: "tool", id: event.id, name: event.name, args: event.args || {}, phase: "running" },
        ],
      }));
    case "tool_result":
      return updateAssistant(state, (turn) => ({
        ...turn,
        blocks: turn.blocks.map((b) =>
          b.kind === "tool" && b.id === event.id
            ? {
                ...b,
                phase: event.ok ? "ok" : "error",
                ms: event.ms,
                cached: Boolean(event.cached),
                code: event.code || null,
                summary: event.summary || "",
              }
            : b,
        ),
      }));
    case "dishes": {
      const { type: _type, ...card } = event;
      return updateAssistant(state, (turn) => ({ ...turn, blocks: [...turn.blocks, { kind: "dishes", ...card }] }));
    }
    case "cart": {
      const signature = cartSignature(event.cart?.items);
      const open = findOpenPreview(state);
      if (open && cartSignature(open.preview.items) !== signature) return closeOpenPreviews(state, "stale");
      return state;
    }
    case "preview": {
      const preview = normalizePreview(event.preview, now);
      const base = closeOpenPreviews(state, "replaced");
      return updateAssistant(base, (turn) => ({
        ...turn,
        blocks: [...turn.blocks, { kind: "preview", preview, text: event.text || "", state: "open", ackAsked: false }],
      }));
    }
    case "ack":
      return updateAssistant(markOpenPreviews(state, { ackAsked: true }), (turn) => ({
        ...turn,
        blocks: [...turn.blocks, { kind: "ack", codes: event.codes || [], messages: event.messages || [], text: event.text || "" }],
      }));
    case "order": {
      const order = normalizeOrder(event.order);
      const turn = state.turns[lastIndex(state.turns, (t) => t.role === "assistant")];
      const tools = turn ? turn.blocks.filter((b) => b.kind === "tool") : [];
      const placed = tools.length > 0 && tools[tools.length - 1].name === "place_order";
      const base = placed ? closeOpenPreviews(state, "placed") : state;
      const tracked = { ...base, tracked: { ...base.tracked, [order.id]: order.status } };
      return updateAssistant(tracked, (current) => ({
        ...current,
        blocks: [...current.blocks, { kind: "order", order, placed, text: event.text || "" }],
      }));
    }
    case "gate":
      return updateAssistant(state, (turn) => ({
        ...turn,
        blocks: [...turn.blocks, { kind: "gate", name: event.name, message: event.message }],
      }));
    case "llm":
      return updateAssistant({ ...state, status: null }, (turn) => ({
        ...turn,
        llm: [
          ...turn.llm,
          {
            model: event.model,
            prompt: event.prompt_tokens,
            completion: event.completion_tokens,
            cached: event.cached_tokens,
            ms: event.ms,
            failovers: event.failovers,
          },
        ],
      }));
    case "error":
      return updateAssistant({ ...state, status: null }, (turn) => ({
        ...turn,
        blocks: [...turn.blocks, { kind: "error", code: event.code, message: event.message }],
      }));
    case "done": {
      const next = updateAssistant({ ...state, running: false, status: null }, (turn) => ({
        ...turn,
        streaming: false,
        runId: event.run_id || null,
        usage: event.usage || null,
        runStatus: event.status || null,
      }));
      return flushTracking({ ...next, conversationId: event.conversation_id || next.conversationId });
    }
    default:
      return state;
  }
}

export function chatReducer(state, action) {
  switch (action.type) {
    case "send": {
      const user = { id: state.nextId, role: "user", text: action.text };
      const assistant = {
        id: state.nextId + 1,
        role: "assistant",
        blocks: [],
        llm: [],
        streaming: true,
        runId: null,
        usage: null,
        runStatus: null,
      };
      return { ...state, turns: [...state.turns, user, assistant], running: true, status: null, nextId: state.nextId + 2 };
    }
    case "event":
      return applyEvent(state, action.event, action.now ?? Date.now());
    case "failed": {
      const next = updateAssistant({ ...state, running: false, status: null }, (turn) => ({
        ...turn,
        streaming: false,
        blocks: [...turn.blocks, { kind: "error", code: action.code || "STREAM_ERROR", message: action.message }],
      }));
      return flushTracking(next);
    }
    case "hydrate": {
      const turns = action.messages.map((message, index) => ({
        id: index + 1,
        role: message.role,
        ...(message.role === "user"
          ? { text: message.content }
          : { blocks: [{ kind: "text", text: message.content }], llm: [], streaming: false, runId: null, usage: null }),
      }));
      return {
        ...initialChat,
        conversationId: action.conversationId,
        turns,
        nextId: turns.length + 1,
      };
    }
    case "order_update":
      return trackOrder(state, action.order, action.now ?? Date.now());
    case "order_paid":
      return payOrder(state, action.order, action.now ?? Date.now());
    case "pending_sync":
      return action.pending ? state : closeOpenPreviews(state, "closed");
    case "invalidate_preview":
      return closeOpenPreviews(state, "stale");
    case "reset":
      return initialChat;
    default:
      return state;
  }
}

export function visibleBlocks(turn) {
  const hidden = turn.blocks
    .filter((b) => (b.kind === "preview" || b.kind === "ack" || b.kind === "order") && b.text)
    .map((b) => b.text.trim());
  return turn.blocks
    .map((block) => {
      if (block.kind !== "text") return block;
      let text = block.text;
      for (const gone of hidden) text = text.split(gone).join("");
      text = text.replace(/\n{3,}/g, "\n\n").trim();
      return text ? { ...block, text } : null;
    })
    .filter(Boolean);
}
