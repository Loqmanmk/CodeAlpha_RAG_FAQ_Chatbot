import type { z } from "zod";

import { ApiError, kindForStatus } from "./errors.ts";
import {
  type ChatRequest,
  type ChatResponse,
  chatRequestSchema,
  chatResponseSchema,
} from "./schemas.ts";

/** Same origin: Vite proxies /api in development, Nginx in production. */
export const API_BASE = "/api/v1";
export const REQUEST_TIMEOUT_MS = 15_000;

interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

/**
 * POST JSON and validate the response shape, so a backend change can never
 * render garbage: anything unexpected becomes a friendly ApiError.
 */
async function postJson<T>(
  path: string,
  body: unknown,
  schema: z.ZodType<T>,
  { signal, timeoutMs = REQUEST_TIMEOUT_MS }: RequestOptions = {},
): Promise<T> {
  if (!navigator.onLine) throw new ApiError("offline");

  const timeout = AbortSignal.timeout(timeoutMs);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
      credentials: "same-origin",
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
  } catch (error) {
    if (signal?.aborted) throw error; // cancelled on purpose: let the caller ignore it
    throw new ApiError(timeout.aborted ? "timeout" : "unexpected");
  }

  if (!response.ok) throw new ApiError(kindForStatus(response.status), response.status);

  const parsed = schema.safeParse(await response.json().catch(() => null));
  if (!parsed.success) throw new ApiError("unexpected", response.status);
  return parsed.data;
}

/** Ask the assistant one question. Input is validated before any request. */
export async function sendChatMessage(
  request: ChatRequest,
  options?: RequestOptions,
): Promise<ChatResponse> {
  const valid = chatRequestSchema.safeParse(request);
  if (!valid.success) throw new ApiError("invalid_input");
  return postJson("/chat", valid.data, chatResponseSchema, options);
}
