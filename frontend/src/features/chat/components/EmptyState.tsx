import { Boxy } from "../../../components/ui/Boxy.tsx";
import { STARTER_QUESTIONS } from "../content.ts";
import { SuggestionChips } from "./SuggestionChips.tsx";

/** First visit: Boxy drops in and waves, says what it can do, and offers one-click starters. */
export function EmptyState({ onAsk }: { onAsk: (question: string) => void }) {
  return (
    <section
      aria-labelledby="welcome-title"
      className="flex flex-col items-center px-2 py-10 text-center sm:py-16"
    >
      <div className="animate-boxy-arrive">
        <Boxy mood="wave" className="size-32 sm:size-40" />
      </div>
      <h2
        id="welcome-title"
        className="mt-6 animate-enter font-display text-display font-semibold tracking-tight [animation-delay:250ms] sm:text-hero"
      >
        Hi! How can we help?
      </h2>
      <p className="mt-3 max-w-md animate-enter text-body text-fg-muted [animation-delay:350ms]">
        I'm Boxy. Ask me about orders, delivery, returns or payments, and I'll find the answer in
        our help center.
      </p>
      <div className="mt-8 flex animate-enter justify-center [animation-delay:450ms] [&_ul]:justify-center">
        <SuggestionChips label="Popular questions" questions={STARTER_QUESTIONS} onAsk={onAsk} />
      </div>
    </section>
  );
}
