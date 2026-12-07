import { useDelayedFlag } from "../../../hooks/useDelayedFlag.ts";
import { SLOW_RESPONSE_MS } from "../content.ts";
import { BotAvatar } from "./BotAvatar.tsx";

const DOT_DELAYS = ["[animation-delay:0ms]", "[animation-delay:150ms]", "[animation-delay:300ms]"];

/** Skeleton bubble with animated dots; mounted only while waiting for an answer. */
export function TypingIndicator() {
  const slow = useDelayedFlag(SLOW_RESPONSE_MS);
  return (
    <div className="flex animate-enter items-start gap-3" role="status">
      <BotAvatar />
      <div className="rounded-bubble rounded-tl-sm border border-border bg-surface-raised px-4 py-3 shadow-raised">
        <span className="sr-only">The assistant is typing</span>
        <span className="flex h-6 items-center gap-1.5" aria-hidden="true">
          {DOT_DELAYS.map((delay) => (
            <span
              key={delay}
              className={`size-2 animate-typing rounded-full bg-fg-muted ${delay}`}
            />
          ))}
        </span>
        {slow && <p className="mt-1 text-small text-fg-muted">Still looking, almost there…</p>}
      </div>
    </div>
  );
}
