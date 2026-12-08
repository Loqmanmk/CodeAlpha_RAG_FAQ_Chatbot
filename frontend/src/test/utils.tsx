import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

import type { ChatResponse } from "../api/schemas.ts";
import { App } from "../App.tsx";
import { AppProviders } from "../app/providers.tsx";

/** Render the whole app at ``path`` with real providers and a user-event session. */
export function renderApp(path = "/") {
  const user = userEvent.setup();
  const view = render(
    <MemoryRouter initialEntries={[path]}>
      <AppProviders>
        <App />
      </AppProviders>
    </MemoryRouter>,
  );
  return { user, ...view };
}

type FakeReply = { status?: number; body: unknown } | "network-error";

/**
 * Replace fetch with a queue of replies (one per request) and record each
 * JSON body sent, so tests can assert on both sides of the conversation.
 */
export function mockFetch(...replies: FakeReply[]) {
  const sent: unknown[] = [];
  const queue = [...replies];
  const fetchMock = vi.fn((_url: string, init?: RequestInit) => {
    sent.push(typeof init?.body === "string" ? JSON.parse(init.body) : undefined);
    const reply = queue.shift();
    if (reply === undefined) return Promise.reject(new Error("Unexpected request"));
    if (reply === "network-error") return Promise.reject(new TypeError("Failed to fetch"));
    return Promise.resolve(
      new Response(JSON.stringify(reply.body), {
        status: reply.status ?? 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, sent };
}

interface ApiCall {
  method: string;
  path: string;
  body: unknown;
}
type ApiHandler = (call: ApiCall) => { status?: number; body?: unknown } | undefined;

/**
 * Fake backend routed by "METHOD /path" (query string included in path), for
 * screens that make several requests. Unmatched requests fail loudly.
 */
export function mockApi(routes: Record<string, ApiHandler>) {
  const calls: ApiCall[] = [];
  const fetchMock = vi.fn((url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.replace("/api/v1", "");
    const body: unknown = typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
    const call = { method, path, body };
    calls.push(call);
    const route = routes[`${method} ${path}`] ?? routes[`${method} ${path.split("?")[0] ?? ""}`];
    const reply = route?.(call);
    if (!reply) return Promise.reject(new Error(`Unexpected request: ${method} ${path}`));
    const status = reply.status ?? 200;
    return Promise.resolve(
      new Response(status === 204 ? null : JSON.stringify(reply.body ?? null), { status }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}

export const answer = (overrides: Partial<ChatResponse> = {}): ChatResponse => ({
  answer: "Standard delivery takes 3 to 5 business days.",
  confidence: 0.92,
  sources: [
    {
      id: 10,
      question: "How long does delivery take?",
      category: "shipping",
      score: 0.92,
      retriever: "hybrid",
    },
    {
      id: 9,
      question: "How much does shipping cost?",
      category: "shipping",
      score: 0.41,
      retriever: "hybrid",
    },
  ],
  suggestions: [],
  is_fallback: false,
  mode: "extractive",
  ...overrides,
});

export const fallback = (suggestions: string[]): ChatResponse => ({
  answer: "I'm not completely sure what you're asking. Did you mean one of these?",
  confidence: 0.31,
  sources: [],
  suggestions,
  is_fallback: true,
  mode: "extractive",
});
