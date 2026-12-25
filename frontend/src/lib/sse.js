import { API_BASE } from "./config.js";
import { ApiError, networkError, toApiError } from "./api.js";

export function createSSEParser(onFrame) {
  let buffer = "";

  function flush(block) {
    let name = "message";
    const data = [];
    for (const line of block.split("\n")) {
      if (!line || line.startsWith(":")) continue;
      const cut = line.indexOf(":");
      const field = cut === -1 ? line : line.slice(0, cut);
      let value = cut === -1 ? "" : line.slice(cut + 1);
      if (value.startsWith(" ")) value = value.slice(1);
      if (field === "event") name = value;
      else if (field === "data") data.push(value);
    }
    if (data.length) onFrame({ event: name, data: data.join("\n") });
  }

  return {
    push(chunk) {
      buffer += chunk.replace(/\r\n?/g, "\n");
      let cut = buffer.indexOf("\n\n");
      while (cut !== -1) {
        flush(buffer.slice(0, cut));
        buffer = buffer.slice(cut + 2);
        cut = buffer.indexOf("\n\n");
      }
    },
    end() {
      if (buffer.trim()) flush(buffer);
      buffer = "";
    },
  };
}

export class StreamInterrupted extends Error {
  constructor() {
    super("The connection closed before Genie finished.");
    this.name = "StreamInterrupted";
  }
}

export async function streamChat({ message, conversationId, token, signal, onEvent, fetchImpl = fetch }) {
  let response;
  try {
    response = await fetchImpl(`${API_BASE}/api/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ message, conversation_id: conversationId || null }),
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw networkError();
  }
  if (!response.ok) throw await toApiError(response);
  if (!response.body) throw new ApiError({ code: "NO_STREAM", message: "This browser cannot stream replies." });

  let finished = false;
  const parser = createSSEParser((frame) => {
    let event;
    try {
      event = JSON.parse(frame.data);
    } catch {
      return;
    }
    if (!event || typeof event !== "object") return;
    if (!event.type) event.type = frame.event;
    if (event.type === "done") finished = true;
    onEvent(event);
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      parser.push(decoder.decode(value, { stream: true }));
    }
    parser.push(decoder.decode());
    parser.end();
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new StreamInterrupted();
  }
  if (!finished) throw new StreamInterrupted();
}

export async function watchOrder({ orderId, token, signal, onOrder, fetchImpl = fetch }) {
  let response;
  try {
    response = await fetchImpl(`${API_BASE}/api/orders/${encodeURIComponent(orderId)}/stream`, {
      headers: { Accept: "text/event-stream", Authorization: `Bearer ${token}` },
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw networkError();
  }
  if (!response.ok) throw await toApiError(response);
  if (!response.body) throw new ApiError({ code: "NO_STREAM", message: "This browser cannot stream updates." });
  let ended = false;
  const parser = createSSEParser((frame) => {
    if (frame.event === "end") {
      ended = true;
      return;
    }
    if (frame.event !== "status") return;
    try {
      const body = JSON.parse(frame.data);
      if (body && body.order) onOrder(body.order);
    } catch {
      return;
    }
  });
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      parser.push(decoder.decode(value, { stream: true }));
    }
    parser.push(decoder.decode());
    parser.end();
  } catch (error) {
    if (signal?.aborted) throw error;
    return false;
  }
  return ended;
}
