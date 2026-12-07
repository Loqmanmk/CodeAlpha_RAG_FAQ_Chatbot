import type { ApiError } from "../../../api/errors.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { AlertIcon, RetryIcon } from "../../../components/ui/icons.tsx";
import { useDelayedFlag } from "../../../hooks/useDelayedFlag.ts";
import { RATE_LIMIT_COOLDOWN_MS } from "../content.ts";

interface BotErrorProps {
  error: ApiError;
  onRetry: () => void;
  busy: boolean;
}

/** A failed reply, with a friendly message and a way forward. */
export function BotError({ error, onRetry, busy }: BotErrorProps) {
  // After "too many requests", give the limiter a moment before allowing a retry.
  const rateLimited = error.kind === "rate_limited";
  const cooledDown = useDelayedFlag(RATE_LIMIT_COOLDOWN_MS) || !rateLimited;
  return (
    <div className="flex animate-enter items-start gap-3">
      <AlertIcon className="mt-1.5 size-6 shrink-0 text-danger" />
      <div className="max-w-[90%] space-y-3 rounded-bubble rounded-tl-sm border border-danger/30 bg-danger-soft px-4 py-3 sm:max-w-[85%]">
        <p className="text-body text-fg">{error.message}</p>
        {error.retryable && (
          <Button onClick={onRetry} disabled={busy || !cooledDown}>
            <RetryIcon className="size-4" />
            Try again
          </Button>
        )}
      </div>
    </div>
  );
}
