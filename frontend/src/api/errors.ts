/** What went wrong, from the user's point of view (never a raw status code). */
export type ApiErrorKind =
  | "offline"
  | "timeout"
  | "rate_limited"
  | "invalid_input"
  | "unauthorized"
  | "wrong_credentials"
  | "conflict"
  | "not_found"
  | "reply_expired"
  | "admin_disabled"
  | "unavailable"
  | "unexpected";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | undefined;

  constructor(kind: ApiErrorKind, status?: number) {
    super(USER_MESSAGES[kind]);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
  }

  /** Whether trying the same thing again can help. */
  get retryable(): boolean {
    return !NOT_RETRYABLE.has(this.kind);
  }
}

const NOT_RETRYABLE = new Set<ApiErrorKind>([
  "invalid_input",
  "unauthorized",
  "wrong_credentials",
  "conflict",
  "not_found",
  "reply_expired",
  "admin_disabled",
]);

/** Short, human copy. No jargon, always a next step. */
export const USER_MESSAGES: Record<ApiErrorKind, string> = {
  offline: "You're offline. Check your connection and try again.",
  timeout: "This is taking longer than usual. Please try again.",
  rate_limited: "You're sending messages a bit too fast. Wait a moment, then try again.",
  invalid_input: "That message can't be sent. Please check it and try again.",
  unauthorized: "Your session has ended. Please sign in again.",
  wrong_credentials: "Wrong username or password.",
  conflict: "A FAQ with this question already exists.",
  not_found: "This FAQ no longer exists. It may have been deleted.",
  reply_expired: "This answer can no longer be rated.",
  admin_disabled: "The admin panel isn't set up on this server yet.",
  unavailable: "The assistant is starting up. Please try again in a few seconds.",
  unexpected: "We couldn't reach the assistant. Please try again.",
};

/** Server error codes we map to a specific message (others fall back to the status). */
const KIND_BY_CODE: Record<string, ApiErrorKind> = {
  invalid_credentials: "wrong_credentials",
  authentication_required: "unauthorized",
  duplicate_question: "conflict",
  admin_disabled: "admin_disabled",
  rate_limited: "rate_limited",
  not_found: "not_found",
  reply_not_found: "reply_expired",
};

const HTTP_BAD_REQUEST = 400;
const HTTP_UNAUTHORIZED = 401;
const HTTP_NOT_FOUND = 404;
const HTTP_CONFLICT = 409;
const HTTP_UNPROCESSABLE = 422;
const HTTP_TOO_MANY_REQUESTS = 429;
const HTTP_SERVICE_UNAVAILABLE = 503;

export function kindForStatus(status: number, code?: string): ApiErrorKind {
  const byCode = code === undefined ? undefined : KIND_BY_CODE[code];
  if (byCode) return byCode;
  switch (status) {
    case HTTP_TOO_MANY_REQUESTS:
      return "rate_limited";
    case HTTP_UNPROCESSABLE:
    case HTTP_BAD_REQUEST:
      return "invalid_input";
    case HTTP_UNAUTHORIZED:
      return "unauthorized";
    case HTTP_NOT_FOUND:
      return "not_found";
    case HTTP_CONFLICT:
      return "conflict";
    case HTTP_SERVICE_UNAVAILABLE:
      return "unavailable";
    default:
      return "unexpected";
  }
}
