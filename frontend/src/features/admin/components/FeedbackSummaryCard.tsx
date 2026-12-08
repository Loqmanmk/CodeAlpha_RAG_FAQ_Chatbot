import { ThumbDownIcon } from "../../../components/ui/icons.tsx";
import { Skeleton } from "../../../components/ui/Skeleton.tsx";
import { useFeedbackSummary } from "../hooks.ts";

function percent(rate: number): string {
  return `${String(Math.round(rate * 100))}%`;
}

/** How helpful the assistant's answers are, and which FAQs to improve first. */
export function FeedbackSummaryCard() {
  const summary = useFeedbackSummary();
  // null before the first rating, undefined while loading: only a number is a rate.
  const rate = summary.data?.helpful_rate;

  return (
    <section
      aria-labelledby="feedback-title"
      className="rounded-bubble border border-border bg-surface-raised p-5 shadow-raised"
    >
      <h2 id="feedback-title" className="text-small font-semibold text-fg">
        Answer feedback
      </h2>

      {summary.isPending && (
        <div aria-busy="true" className="mt-3 space-y-2">
          <Skeleton className="h-6 w-1/3" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      )}

      {summary.isError && (
        <p className="mt-2 text-small text-fg-muted">Feedback isn't available right now.</p>
      )}

      {summary.data?.total === 0 && (
        <p className="mt-2 text-small text-fg-muted">
          No ratings yet. Visitors can rate each answer with a thumbs up or down.
        </p>
      )}

      {summary.data && typeof rate === "number" && (
        <div className="mt-2 space-y-4">
          <p className="text-small text-fg-muted">
            <span className="text-heading font-semibold text-fg">{percent(rate)}</span> helpful ·{" "}
            {summary.data.total} {summary.data.total === 1 ? "rating" : "ratings"}
          </p>
          {summary.data.most_unhelpful.length > 0 && (
            <div>
              <h3 className="mb-2 text-caption font-medium text-fg-muted">
                Most often not helpful: worth rewriting
              </h3>
              <ul className="space-y-1.5">
                {summary.data.most_unhelpful.map((item) => (
                  <li
                    key={item.faq_id}
                    className="flex items-center justify-between gap-3 text-small"
                  >
                    <span className="truncate text-fg">
                      {item.question ?? `Deleted FAQ #${String(item.faq_id)}`}
                    </span>
                    <span className="inline-flex shrink-0 items-center gap-1 font-mono text-caption text-danger">
                      <ThumbDownIcon className="size-3.5" />
                      {item.unhelpful}
                      <span className="sr-only"> not helpful</span>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
