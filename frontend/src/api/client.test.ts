import { describe, expect, it, vi } from "vitest";

import { answer, mockFetch, setOnline, sseBody } from "../test/utils.tsx";
import { streamChatMessage } from "./client.ts";
import { ApiError, kindForStatus } from "./errors.ts";

async function errorOf(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    if (error instanceof ApiError) return error;
    throw error;
  }
  throw new Error("Expected the request to fail");
}

describe("streamChatMessage", () => {
  it("posts JSON to the versioned endpoint and returns the validated reply", async () => {
    const { fetchMock } = mockFetch({ body: answer() });

    const reply = await streamChatMessage({ message: "  hi  " });

    expect(reply.sources[0]?.id).toBe(10);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/chat/stream",
      expect.objectContaining({ method: "POST" }),
    );
    expect(fetchMock.mock.calls[0]?.[1]?.body).toBe(JSON.stringify({ message: "hi" }));
  });

  it.each([
    ["blank", { message: "   " }],
    ["too long", { message: "x".repeat(501) }],
    ["bad session id", { message: "hi", session_id: "no spaces allowed" }],
  ])("rejects %s input before any request", async (_label, request) => {
    const { fetchMock } = mockFetch();
    expect((await errorOf(streamChatMessage(request))).kind).toBe("invalid_input");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("maps a network failure to a friendly error", async () => {
    mockFetch("network-error");
    const error = await errorOf(streamChatMessage({ message: "hi" }));
    expect(error.kind).toBe("unexpected");
    expect(error.retryable).toBe(true);
  });

  it("reports a timeout", async () => {
    vi.stubGlobal(
      "fetch",
      (_url: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => {
            reject(new DOMException("aborted", "AbortError"));
          });
        }),
    );
    const error = await errorOf(streamChatMessage({ message: "hi" }, { timeoutMs: 10 }));
    expect(error.kind).toBe("timeout");
  });

  it("does not hide a deliberate cancel", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new DOMException("aborted", "AbortError")));
    const controller = new AbortController();
    controller.abort();
    await expect(
      streamChatMessage({ message: "hi" }, { signal: controller.signal }),
    ).rejects.toThrow("aborted");
  });

  it("refuses to send while offline", async () => {
    setOnline(false);
    expect((await errorOf(streamChatMessage({ message: "hi" }))).kind).toBe("offline");
  });

  it("rejects a reply that does not match the contract", async () => {
    mockFetch({ body: { ...answer(), confidence: 7 } });
    expect((await errorOf(streamChatMessage({ message: "hi" }))).kind).toBe("unexpected");
  });

  it("turns HTTP errors into user-facing kinds", async () => {
    mockFetch({ status: 503, body: {} });
    const error = await errorOf(streamChatMessage({ message: "hi" }));
    expect(error.kind).toBe("unavailable");
    expect(error.status).toBe(503);
  });
});

describe("kindForStatus", () => {
  it.each([
    [429, "rate_limited"],
    [422, "invalid_input"],
    [400, "invalid_input"],
    [503, "unavailable"],
    [500, "unexpected"],
  ])("%i -> %s", (status, kind) => {
    expect(kindForStatus(status)).toBe(kind);
  });

  it("does not offer retry for invalid input", () => {
    expect(new ApiError("invalid_input").retryable).toBe(false);
  });
});

describe("streamChatMessage events", () => {
  it("passes each token to onToken and resolves with the final reply", async () => {
    mockFetch({ body: sseBody(answer(), ["Standard ", "delivery"]) });
    const tokens: string[] = [];

    const reply = await streamChatMessage({ message: "hi" }, { onToken: (t) => tokens.push(t) });

    expect(tokens).toEqual(["Standard ", "delivery"]);
    expect(reply.answer).toBe(answer().answer);
  });

  it("parses events split across network chunks", async () => {
    const full = sseBody(answer(), ["one ", "two"]);
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (let i = 0; i < full.length; i += 7)
          controller.enqueue(encoder.encode(full.slice(i, i + 7)));
        controller.close();
      },
    });
    vi.stubGlobal("fetch", () => Promise.resolve(new Response(body)));
    const tokens: string[] = [];

    const reply = await streamChatMessage({ message: "hi" }, { onToken: (t) => tokens.push(t) });

    expect(tokens.join("")).toBe("one two");
    expect(reply.confidence).toBe(0.92);
  });

  it("ignores comments and unknown events", async () => {
    mockFetch({ body: `: keep-alive\n\nevent: ping\ndata: {}\n\n${sseBody(answer())}` });
    expect((await streamChatMessage({ message: "hi" })).mode).toBe("extractive");
  });

  it.each([
    ["malformed JSON", "event: done\ndata: {nope\n\n"],
    ["in-band error", 'event: error\ndata: {"error": {"code": "x", "message": "y"}}\n\n'],
    ["no final reply", 'event: token\ndata: {"text": "a"}\n\n'],
  ])("fails cleanly on %s", async (_label, body) => {
    mockFetch({ body });
    expect((await errorOf(streamChatMessage({ message: "hi" }))).kind).toBe("unexpected");
  });

  it("fails cleanly when the connection drops mid-stream", async () => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new TextEncoder().encode('event: token\ndata: {"text": "a"}\n\n'));
        controller.error(new TypeError("network lost"));
      },
    });
    vi.stubGlobal("fetch", () => Promise.resolve(new Response(body)));
    expect((await errorOf(streamChatMessage({ message: "hi" }))).kind).toBe("unexpected");
  });
});
