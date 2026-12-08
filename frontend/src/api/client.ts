import { z } from "zod";

import { ApiError, kindForStatus } from "./errors.ts";
import {
  type ChatRequest,
  type ChatResponse,
  chatRequestSchema,
  chatResponseSchema,
  errorResponseSchema,
  type Faq,
  type FaqCategory,
  type FaqInput,
  faqListSchema,
  faqSchema,
  type FeedbackSummary,
  feedbackSummarySchema,
  type Session,
  sessionSchema,
} from "./schemas.ts";

/** Same origin: Vite proxies /api in development, Nginx in production. */
export const API_BASE = "/api/v1";
export const REQUEST_TIMEOUT_MS = 15_000;
const HTTP_NO_CONTENT = 204;

interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

type Method = "GET" | "POST" | "PUT" | "DELETE";

/**
 * Call the API and validate the response shape, so a backend change can never
 * render garbage: anything unexpected becomes a friendly ApiError.
 * The admin session cookie is httpOnly: it travels automatically and is never
 * readable from JavaScript.
 */
async function open(
  method: Method,
  path: string,
  { body, signal, timeoutMs = REQUEST_TIMEOUT_MS }: RequestOptions & { body?: unknown },
  accept = "application/json",
): Promise<{ response: Response; timeout: AbortSignal }> {
  if (!navigator.onLine) throw new ApiError("offline");

  const timeout = AbortSignal.timeout(timeoutMs);
  let response: Response;
  try {
    const payload: RequestInit =
      body === undefined
        ? { headers: { Accept: accept } }
        : {
            headers: { "Content-Type": "application/json", Accept: accept },
            body: JSON.stringify(body),
          };
    response = await fetch(`${API_BASE}${path}`, {
      ...payload,
      method,
      credentials: "same-origin",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  } catch (error) {
    if (signal?.aborted) throw error; // cancelled on purpose: let the caller ignore it
    throw new ApiError(timeout.aborted ? "timeout" : "unexpected");
  }

  if (!response.ok) {
    const json: unknown = await response.json().catch(() => null);
    const error = errorResponseSchema.safeParse(json);
    throw new ApiError(kindForStatus(response.status, error.data?.error.code), response.status);
  }
  return { response, timeout };
}

async function request<T>(
  method: Method,
  path: string,
  schema: z.ZodType<T>,
  options: RequestOptions & { body?: unknown } = {},
): Promise<T> {
  const { response } = await open(method, path, options);
  const json: unknown =
    response.status === HTTP_NO_CONTENT ? null : await response.json().catch(() => null);
  const parsed = schema.safeParse(json);
  if (!parsed.success) throw new ApiError("unexpected", response.status);
  return parsed.data;
}

const noContent = z.null();

// ------------------------------------------------------------------ chat (streamed)

/** A RAG answer can take a while to write; the timeout covers the whole stream. */
export const STREAM_TIMEOUT_MS = 60_000;
const tokenSchema = z.object({ text: z.string() });

interface StreamOptions extends RequestOptions {
  /** Called with each piece of text while the answer is being written. */
  onToken?: (text: string) => void;
}

/**
 * Ask the assistant one question over server-sent events. Text pieces go to
 * ``onToken``; the promise resolves with the final ``done`` reply, which is
 * authoritative (it replaces the streamed text). Input is validated first.
 */
export async function streamChatMessage(
  chat: ChatRequest,
  { onToken, timeoutMs = STREAM_TIMEOUT_MS, ...options }: StreamOptions = {},
): Promise<ChatResponse> {
  const valid = chatRequestSchema.safeParse(chat);
  if (!valid.success) throw new ApiError("invalid_input");

  const { response, timeout } = await open(
    "POST",
    "/chat/stream",
    { ...options, timeoutMs, body: valid.data },
    "text/event-stream",
  );
  if (!response.body) throw new ApiError("unexpected", response.status);

  let final: ChatResponse | undefined;
  const handle = ({ event, data }: SseEvent) => {
    if (event === "token") {
      const token = tokenSchema.safeParse(data);
      if (token.success) onToken?.(token.data.text);
    } else if (event === "done") {
      const reply = chatResponseSchema.safeParse(data);
      if (!reply.success) throw new ApiError("unexpected");
      final = reply.data;
    } else if (event === "error") {
      throw new ApiError("unexpected");
    }
  };

  try {
    await readSse(response.body, handle);
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (options.signal?.aborted) throw error;
    throw new ApiError(timeout.aborted ? "timeout" : "unexpected");
  }
  if (!final) throw new ApiError("unexpected"); // stream ended early
  return final;
}

interface SseEvent {
  event: string;
  data: unknown;
}

/** Parse a server-sent event stream (``event:`` / ``data:`` blocks separated by blank lines). */
async function readSse(body: ReadableStream<Uint8Array>, onEvent: (e: SseEvent) => void) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const parsed = parseSseBlock(block);
      if (parsed) onEvent(parsed);
      boundary = buffer.indexOf("\n\n");
    }
    if (done) return;
  }
}

function parseSseBlock(block: string): SseEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice("event:".length).trim();
    else if (line.startsWith("data:")) data.push(line.slice("data:".length).trimStart());
  }
  if (data.length === 0) return null;
  try {
    return { event, data: JSON.parse(data.join("\n")) as unknown };
  } catch {
    throw new ApiError("unexpected");
  }
}

// ------------------------------------------------------------------ FAQs

export interface FaqFilters {
  q?: string;
  category?: FaqCategory | undefined;
}

export function listFaqs(filters: FaqFilters = {}, options?: RequestOptions): Promise<Faq[]> {
  const params = new URLSearchParams();
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  if (filters.category) params.set("category", filters.category);
  const query = params.size > 0 ? `?${params.toString()}` : "";
  return request("GET", `/faqs${query}`, faqListSchema, options);
}

export function createFaq(input: FaqInput): Promise<Faq> {
  return request("POST", "/faqs", faqSchema, { body: input });
}

export function updateFaq(id: number, input: FaqInput): Promise<Faq> {
  return request("PUT", `/faqs/${String(id)}`, faqSchema, { body: input });
}

export async function deleteFaq(id: number): Promise<void> {
  await request("DELETE", `/faqs/${String(id)}`, noContent);
}

// ------------------------------------------------------------------ admin session

export async function login(username: string, password: string): Promise<void> {
  await request("POST", "/auth/login", noContent, { body: { username, password } });
}

export async function logout(): Promise<void> {
  await request("POST", "/auth/logout", noContent);
}

/** The signed-in admin, or null when there is no valid session. */
export async function getSession(options?: RequestOptions): Promise<Session | null> {
  try {
    return await request("GET", "/auth/me", sessionSchema, options);
  } catch (error) {
    if (error instanceof ApiError && error.kind === "unauthorized") return null;
    throw error;
  }
}

// ------------------------------------------------------------------ feedback

/** Thumbs up (helpful) or down on one reply; voting again changes the vote. */
export async function sendFeedback(messageId: string, helpful: boolean): Promise<void> {
  await request("POST", "/feedback", noContent, { body: { message_id: messageId, helpful } });
}

/** Admin only: share of helpful answers and the FAQs that most often didn't help. */
export function getFeedbackSummary(options?: RequestOptions): Promise<FeedbackSummary> {
  return request("GET", "/feedback/summary", feedbackSummarySchema, options);
}
