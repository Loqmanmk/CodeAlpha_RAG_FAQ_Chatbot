import type { ChatResponse } from "../../../api/schemas.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { CopyIcon, DocumentIcon } from "../../../components/ui/icons.tsx";
import { useToast } from "../../../components/ui/useToast.ts";
import { replyMood } from "../confidence.ts";
import { CATEGORY_LABELS } from "../content.ts";
import { BotAvatar } from "./BotAvatar.tsx";
import { ConfidenceMeter } from "./ConfidenceMeter.tsx";
import { FeedbackButtons } from "./FeedbackButtons.tsx";
import { SuggestionChips } from "./SuggestionChips.tsx";

interface BotAnswerProps {
  response: ChatResponse;
  onAsk: (question: string) => void;
  busy: boolean;
}

function sourceCountLabel(count: number): string {
  return count === 1 ? "1 help-center answer" : `${String(count)} help-center answers`;
}

/**
 * One assistant reply: a sourced answer, or a "did you mean" fallback.
 * Extractive answers show their FAQ and related questions; AI-written (RAG)
 * answers say so and list every FAQ they cite, so users can check the source.
 */
export function BotAnswer({ response, onAsk, busy }: BotAnswerProps) {
  const toast = useToast();
  const [best, ...related] = response.sources;
  const isRag = response.mode === "rag";

  const copy = () => {
    navigator.clipboard.writeText(response.answer).then(
      () => {
        toast.show("Answer copied");
      },
      () => {
        toast.show("Couldn't copy the answer");
      },
    );
  };

  return (
    <div className="flex items-start gap-2.5 sm:gap-3">
      <BotAvatar mood={replyMood(response.is_fallback, response.confidence)} />
      <article
        aria-label="Assistant"
        className="sticker min-w-0 max-w-[90%] animate-pop space-y-3 rounded-bubble rounded-tl-sm bg-surface-raised px-4 py-3 sm:max-w-[85%]"
      >
        <p className="whitespace-pre-line text-body text-fg">{response.answer}</p>

        {response.is_fallback ? (
          <SuggestionChips
            label="Suggested questions"
            questions={response.suggestions}
            onAsk={onAsk}
            disabled={busy}
          />
        ) : (
          best && (
            <>
              <footer className="flex items-start justify-between gap-3 border-t-2 border-dashed border-border-strong pt-3">
                <div className="min-w-0 space-y-1.5">
                  {isRag && (
                    <p className="text-caption font-semibold text-accent-strong">
                      Written by AI from {sourceCountLabel(response.sources.length)}
                    </p>
                  )}
                  <ul aria-label={isRag ? "Sources" : "Source"} className="space-y-1">
                    {(isRag ? response.sources : [best]).map((source) => (
                      <li
                        key={source.id}
                        className="flex items-center gap-1.5 text-small font-medium text-fg"
                      >
                        <DocumentIcon className="size-4 shrink-0 text-fg-muted" />
                        <span className="truncate">{source.question}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-fg-muted">
                    <span className="rounded-full bg-surface-sunken px-2 py-0.5 font-medium text-fg">
                      {CATEGORY_LABELS[best.category]}
                    </span>
                    <ConfidenceMeter score={response.confidence} />
                  </p>
                </div>
                <Button variant="ghost" size="icon" onClick={copy} aria-label="Copy answer">
                  <CopyIcon className="size-4" />
                </Button>
              </footer>
              {!isRag && (
                <SuggestionChips
                  label="Related questions"
                  questions={related.map((source) => source.question)}
                  onAsk={onAsk}
                  disabled={busy}
                />
              )}
            </>
          )
        )}
        {response.message_id && <FeedbackButtons messageId={response.message_id} />}
      </article>
    </div>
  );
}
