import { LogoMark } from "../../../components/ui/icons.tsx";
import { STARTER_QUESTIONS } from "../content.ts";
import { SuggestionChips } from "./SuggestionChips.tsx";

/** First visit: say what the assistant does and offer one-click starters. */
export function EmptyState({ onAsk }: { onAsk: (question: string) => void }) {
  return (
    <section
      aria-labelledby="welcome-title"
      className="flex animate-enter flex-col items-center px-2 py-12 text-center sm:py-20"
    >
      <LogoMark className="size-12" />
      <h2
        id="welcome-title"
        className="mt-6 text-heading font-semibold tracking-tight sm:text-display"
      >
        Hi! How can we help?
      </h2>
      <p className="mt-2 max-w-md text-body text-fg-muted">
        Ask about orders, delivery, returns or payments. Answers come straight from our help center.
      </p>
      <div className="mt-8 flex justify-center [&_ul]:justify-center">
        <SuggestionChips label="Popular questions" questions={STARTER_QUESTIONS} onAsk={onAsk} />
      </div>
    </section>
  );
}
