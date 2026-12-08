import { BotAvatar } from "./BotAvatar.tsx";

/**
 * The answer while the AI is writing it. Screen readers get one short status
 * instead of every word; the full answer is announced once it is complete.
 */
export function StreamingAnswer({ text }: { text: string }) {
  return (
    <div className="flex items-start gap-2.5 sm:gap-3">
      <BotAvatar mood="talking" />
      <div className="sticker max-w-[90%] rounded-bubble rounded-tl-sm bg-surface-raised px-4 py-3 sm:max-w-[85%]">
        <span role="status" className="sr-only">
          The assistant is writing an answer
        </span>
        <p aria-hidden="true" className="whitespace-pre-line text-body text-fg">
          {text}
          <span className="ml-0.5 inline-block h-4 w-1.5 animate-pulse rounded-sm bg-accent align-middle" />
        </p>
      </div>
    </div>
  );
}
