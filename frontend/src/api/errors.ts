/** What went wrong, from the user's point of view (never a raw status code). */
export type ApiErrorKind =
  "offline" | "timeout" | "rate_limited" | "invalid_input" | "unavailable" | "unexpected";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | undefined;

  constructor(kind: ApiErrorKind, status?: number) {
    super(USER_MESSAGES[kind]);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
  }

  /** Whether trying again can help (it can't for invalid input). */
  get retryable(): boolean {
    return this.kind !== "invalid_input";
  }
}

/** Short, human copy shown in the chat. No jargon, always a next step. */
export const USER_MESSAGES: Record<ApiErrorKind, string> = {
  offline: "You're offline. Check your connection and try again.",
  timeout: "This is taking longer than usual. Please try again.",
  rate_limited: "You're sending messages a bit too fast. Wait a moment, then try again.",
  invalid_input: "That message can't be sent. Please check it and try again.",
  unavailable: "The assistant is starting up. Please try again in a few seconds.",
  unexpected: "We couldn't reach the assistant. Please try again.",
};

const HTTP_TOO_MANY_REQUESTS = 429;
const HTTP_UNPROCESSABLE = 422;
const HTTP_BAD_REQUEST = 400;
const HTTP_SERVICE_UNAVAILABLE = 503;

export function kindForStatus(status: number): ApiErrorKind {
  if (status === HTTP_TOO_MANY_REQUESTS) return "rate_limited";
  if (status === HTTP_UNPROCESSABLE || status === HTTP_BAD_REQUEST) return "invalid_input";
  if (status === HTTP_SERVICE_UNAVAILABLE) return "unavailable";
  return "unexpected";
}
