import { useDelayedFlag } from "../../../hooks/useDelayedFlag.ts";
import { SLOW_RESPONSE_MS } from "../content.ts";
import { BotAvatar } from "./BotAvatar.tsx";

const DOT_DELAYS = ["[animation-delay:0ms]", "[animation-delay:150ms]", "[animation-delay:300ms]"];

/** Boxy rummages through its flaps while the answer is on its way. */
export function TypingIndicator() {
  const slow = useDelayedFlag(SLOW_RESPONSE_MS);
  return (
    <div className="flex items-start gap-2.5 sm:gap-3" role="status">
      <BotAvatar mood="thinking" />
      <div className="sticker animate-pop rounded-bubble rounded-tl-sm bg-surface-raised px-4 py-3">
        <span className="sr-only">The assistant is typing</span>
        <span className="flex h-6 items-center gap-1.5" aria-hidden="true">
          {DOT_DELAYS.map((delay) => (
            <span
              key={delay}
              className={`size-2.5 animate-typing rounded-[3px] bg-cardboard-dark ${delay}`}
            />
          ))}
        </span>
        {slow && <p className="mt-1 text-small text-fg-muted">Still looking, almost there…</p>}
      </div>
    </div>
  );
}
