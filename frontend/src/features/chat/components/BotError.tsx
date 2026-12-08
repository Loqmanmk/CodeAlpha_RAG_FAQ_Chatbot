import type { ApiError } from "../../../api/errors.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { RetryIcon } from "../../../components/ui/icons.tsx";
import { useDelayedFlag } from "../../../hooks/useDelayedFlag.ts";
import { RATE_LIMIT_COOLDOWN_MS } from "../content.ts";
import { BotAvatar } from "./BotAvatar.tsx";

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
    <div className="flex items-start gap-2.5 sm:gap-3">
      <BotAvatar mood="oops" />
      <div className="sticker max-w-[90%] animate-pop space-y-3 rounded-bubble rounded-tl-sm bg-danger-soft px-4 py-3 sm:max-w-[85%]">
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
