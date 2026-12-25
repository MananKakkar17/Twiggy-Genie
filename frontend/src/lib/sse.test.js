import { describe, expect, it } from "vitest";
import { createSSEParser, StreamInterrupted, streamChat, watchOrder } from "./sse.js";

function frames(chunks) {
  const out = [];
  const parser = createSSEParser((f) => out.push(f));
  chunks.forEach((c) => parser.push(c));
  parser.end();
  return out;
}

function streamOf(parts, { fail = false } = {}) {
  const encoder = new TextEncoder();
  let i = 0;
  return new ReadableStream({
    pull(controller) {
      if (i < parts.length) controller.enqueue(encoder.encode(parts[i++]));
      else if (fail) controller.error(new Error("socket reset"));
      else controller.close();
    },
  });
}

function fakeFetch(body, init = {}) {
  return async () => new Response(body, { status: 200, ...init });
}

const frame = (event) => `event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`;

describe("SSE parser", () => {
  it("parses a whole frame", () => {
    expect(frames(['event: text\ndata: {"a":1}\n\n'])).toEqual([{ event: "text", data: '{"a":1}' }]);
  });

  it("joins a frame split in the middle of a word and across the blank line", () => {
    const out = frames(['event: te', 'xt\ndata: {"a"', ":1}\n", "\nevent: done\ndata: {}\n\n"]);
    expect(out).toEqual([
      { event: "text", data: '{"a":1}' },
      { event: "done", data: "{}" },
    ]);
  });

  it("accepts CRLF and lone CR line endings", () => {
    expect(frames(["event: a\r\ndata: 1\r\n\r\nevent: b\rdata: 2\r\r"]).map((f) => f.event)).toEqual(["a", "b"]);
  });

  it("joins multi-line data and ignores comments", () => {
    expect(frames([": keep-alive\n\nevent: x\ndata: one\ndata: two\n\n"])).toEqual([{ event: "x", data: "one\ntwo" }]);
  });

  it("flushes a final frame that has no blank line after it", () => {
    expect(frames(["event: done\ndata: {}"])).toEqual([{ event: "done", data: "{}" }]);
  });

  it("keeps unicode that is cut in half between chunks", async () => {
    const encoder = new TextEncoder();
    const bytes = encoder.encode(frame({ type: "text", delta: "₹189 पनीर" }) + frame({ type: "done" }));
    const cut = 30;
    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(bytes.slice(0, cut));
        controller.enqueue(bytes.slice(cut));
        controller.close();
      },
    });
    const events = [];
    await streamChat({ message: "hi", token: "t", onEvent: (e) => events.push(e), fetchImpl: fakeFetch(stream) });
    expect(events[0].delta).toBe("₹189 पनीर");
  });
});

describe("streamChat", () => {
  it("delivers events in order and resolves after done", async () => {
    const events = [];
    const body = streamOf([frame({ type: "run_started" }), frame({ type: "text", delta: "Hi" }), frame({ type: "done" })]);
    await streamChat({ message: "hi", token: "t", onEvent: (e) => events.push(e.type), fetchImpl: fakeFetch(body) });
    expect(events).toEqual(["run_started", "text", "done"]);
  });

  it("raises StreamInterrupted when the connection closes before done", async () => {
    const body = streamOf([frame({ type: "run_started" }), frame({ type: "text", delta: "Hi" })]);
    await expect(
      streamChat({ message: "hi", token: "t", onEvent: () => {}, fetchImpl: fakeFetch(body) }),
    ).rejects.toBeInstanceOf(StreamInterrupted);
  });

  it("raises StreamInterrupted when the socket resets mid-stream", async () => {
    const body = streamOf([frame({ type: "run_started" })], { fail: true });
    await expect(
      streamChat({ message: "hi", token: "t", onEvent: () => {}, fetchImpl: fakeFetch(body) }),
    ).rejects.toBeInstanceOf(StreamInterrupted);
  });

  it("skips a frame with broken JSON and keeps going", async () => {
    const events = [];
    const body = streamOf(["event: text\ndata: {oops\n\n", frame({ type: "done" })]);
    await streamChat({ message: "hi", token: "t", onEvent: (e) => events.push(e.type), fetchImpl: fakeFetch(body) });
    expect(events).toEqual(["done"]);
  });

  it("turns an error response into an ApiError with the server's code", async () => {
    const fetchImpl = async () =>
      new Response(JSON.stringify({ error: { code: "CONVERSATION_BUSY", message: "Still answering." } }), {
        status: 409,
      });
    await expect(streamChat({ message: "hi", token: "t", onEvent: () => {}, fetchImpl })).rejects.toMatchObject({
      status: 409,
      code: "CONVERSATION_BUSY",
      message: "Still answering.",
    });
  });

  it("reports a network failure in plain words", async () => {
    const fetchImpl = async () => {
      throw new TypeError("Failed to fetch");
    };
    await expect(streamChat({ message: "hi", token: "t", onEvent: () => {}, fetchImpl })).rejects.toMatchObject({
      code: "NETWORK",
    });
  });

  it("passes an abort through untouched", async () => {
    const controller = new AbortController();
    controller.abort();
    const fetchImpl = async (_url, init) => {
      if (init.signal.aborted) throw new DOMException("aborted", "AbortError");
      return new Response("");
    };
    await expect(
      streamChat({ message: "hi", token: "t", signal: controller.signal, onEvent: () => {}, fetchImpl }),
    ).rejects.toMatchObject({ name: "AbortError" });
  });

  it("sends the token and conversation id", async () => {
    let seen;
    const fetchImpl = async (_url, init) => {
      seen = init;
      return new Response(streamOf([frame({ type: "done" })]), { status: 200 });
    };
    await streamChat({ message: "yes", conversationId: "abc", token: "secret", onEvent: () => {}, fetchImpl });
    expect(seen.headers.Authorization).toBe("Bearer secret");
    expect(JSON.parse(seen.body)).toEqual({ message: "yes", conversation_id: "abc" });
  });
});

describe("watchOrder", () => {
  it("hands every status to the caller and reports a clean end", async () => {
    const seen = [];
    const body = streamOf([
      frame({ type: "status", order: { id: "o1", status: "PLACED" } }),
      ": ping\n\n",
      frame({ type: "status", order: { id: "o1", status: "ACCEPTED" } }),
      frame({ type: "end" }),
    ]);
    const ended = await watchOrder({ orderId: "o1", token: "t", onOrder: (o) => seen.push(o.status), fetchImpl: fakeFetch(body) });
    expect(ended).toBe(true);
    expect(seen).toEqual(["PLACED", "ACCEPTED"]);
  });

  it("returns false when the connection drops before the end", async () => {
    const seen = [];
    const body = streamOf([frame({ type: "status", order: { id: "o1", status: "PLACED" } })], { fail: true });
    const ended = await watchOrder({ orderId: "o1", token: "t", onOrder: (o) => seen.push(o.status), fetchImpl: fakeFetch(body) });
    expect(ended).toBe(false);
    expect(seen).toEqual(["PLACED"]);
  });

  it("raises the server's error for an order that is not yours", async () => {
    const fetchImpl = async () => new Response(JSON.stringify({ error: { code: "ORDER_NOT_FOUND", message: "No order" } }), { status: 404 });
    await expect(watchOrder({ orderId: "x", token: "t", onOrder: () => {}, fetchImpl })).rejects.toMatchObject({ status: 404 });
  });
});
