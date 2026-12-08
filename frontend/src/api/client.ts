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
async function request<T>(
  method: Method,
  path: string,
  schema: z.ZodType<T>,
  { body, signal, timeoutMs = REQUEST_TIMEOUT_MS }: RequestOptions & { body?: unknown } = {},
): Promise<T> {
  if (!navigator.onLine) throw new ApiError("offline");

  const timeout = AbortSignal.timeout(timeoutMs);
  let response: Response;
  try {
    const payload: RequestInit =
      body === undefined
        ? { headers: { Accept: "application/json" } }
        : {
            headers: { "Content-Type": "application/json", Accept: "application/json" },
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

  const json: unknown =
    response.status === HTTP_NO_CONTENT ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const error = errorResponseSchema.safeParse(json);
    throw new ApiError(kindForStatus(response.status, error.data?.error.code), response.status);
  }

  const parsed = schema.safeParse(json);
  if (!parsed.success) throw new ApiError("unexpected", response.status);
  return parsed.data;
}

const noContent = z.null();

// ------------------------------------------------------------------ chat

/** Ask the assistant one question. Input is validated before any request. */
export async function sendChatMessage(
  chat: ChatRequest,
  options?: RequestOptions,
): Promise<ChatResponse> {
  const valid = chatRequestSchema.safeParse(chat);
  if (!valid.success) throw new ApiError("invalid_input");
  return request("POST", "/chat", chatResponseSchema, { ...options, body: valid.data });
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
