import { describe, expect, it, vi } from "vitest";

import { answer, mockFetch } from "../test/utils.tsx";
import { sendChatMessage } from "./client.ts";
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

describe("sendChatMessage", () => {
  it("posts JSON to the versioned endpoint and returns the validated reply", async () => {
    const { fetchMock } = mockFetch({ body: answer() });

    const reply = await sendChatMessage({ message: "  hi  " });

    expect(reply.sources[0]?.id).toBe(10);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/chat",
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
    expect((await errorOf(sendChatMessage(request))).kind).toBe("invalid_input");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("maps a network failure to a friendly error", async () => {
    mockFetch("network-error");
    const error = await errorOf(sendChatMessage({ message: "hi" }));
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
    const error = await errorOf(sendChatMessage({ message: "hi" }, { timeoutMs: 10 }));
    expect(error.kind).toBe("timeout");
  });

  it("does not hide a deliberate cancel", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new DOMException("aborted", "AbortError")));
    const controller = new AbortController();
    controller.abort();
    await expect(sendChatMessage({ message: "hi" }, { signal: controller.signal })).rejects.toThrow(
      "aborted",
    );
  });

  it("refuses to send while offline", async () => {
    const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
    expect((await errorOf(sendChatMessage({ message: "hi" }))).kind).toBe("offline");
    online.mockRestore();
  });

  it("rejects a reply that does not match the contract", async () => {
    mockFetch({ body: { ...answer(), confidence: 7 } });
    expect((await errorOf(sendChatMessage({ message: "hi" }))).kind).toBe("unexpected");
  });

  it("turns HTTP errors into user-facing kinds", async () => {
    mockFetch({ status: 503, body: {} });
    const error = await errorOf(sendChatMessage({ message: "hi" }));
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
