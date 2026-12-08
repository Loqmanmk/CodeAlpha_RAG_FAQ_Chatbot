import type { Faq } from "../../../api/schemas.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { AlertIcon, RetryIcon } from "../../../components/ui/icons.tsx";
import { Skeleton } from "../../../components/ui/Skeleton.tsx";
import { CATEGORY_LABELS } from "../../chat/content.ts";

const SKELETON_ROWS = 5;

interface FaqListProps {
  faqs: Faq[] | undefined;
  loading: boolean;
  error: Error | null;
  onRetry: () => void;
  onEdit: (faq: Faq) => void;
  onDelete: (faq: Faq) => void;
}

/** FAQs as rows on wide screens and stacked cards on phones (one markup, two layouts). */
export function FaqList({ faqs, loading, error, onRetry, onEdit, onDelete }: FaqListProps) {
  if (error && !faqs) {
    return (
      <div
        role="alert"
        className="flex flex-col items-center gap-3 rounded-bubble border border-danger/30 bg-danger-soft px-6 py-10 text-center"
      >
        <AlertIcon className="size-6 text-danger" />
        <p className="text-body">{error.message}</p>
        <Button onClick={onRetry}>
          <RetryIcon className="size-4" />
          Try again
        </Button>
      </div>
    );
  }

  if (loading && !faqs) {
    return (
      <ul
        aria-busy="true"
        aria-label="Loading FAQs"
        className="divide-y divide-border rounded-bubble border border-border bg-surface-raised"
      >
        {Array.from({ length: SKELETON_ROWS }, (_, i) => (
          <li key={i} className="space-y-2 px-4 py-4">
            <Skeleton className="h-4 w-2/3" />
            <Skeleton className="h-3 w-full" />
          </li>
        ))}
      </ul>
    );
  }

  if (!faqs || faqs.length === 0) {
    return (
      <div className="rounded-bubble border border-dashed border-border-strong px-6 py-12 text-center">
        <p className="text-body font-medium">No FAQs match your search</p>
        <p className="mt-1 text-small text-fg-muted">
          Try other words, or clear the category filter.
        </p>
      </div>
    );
  }

  return (
    <ul
      aria-label="FAQs"
      className="divide-y divide-border overflow-hidden rounded-bubble border border-border bg-surface-raised shadow-raised"
    >
      {faqs.map((faq) => (
        <li key={faq.id} className="grid gap-3 px-4 py-4 md:grid-cols-[1fr_auto] md:items-center">
          <div className="min-w-0 space-y-1.5">
            <p className="font-medium text-fg">{faq.question}</p>
            <p className="line-clamp-2 text-small text-fg-muted">{faq.answer}</p>
            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
              <span className="rounded-full bg-accent-soft px-2 py-0.5 text-caption font-medium text-accent-strong">
                {CATEGORY_LABELS[faq.category]}
              </span>
              {faq.tags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-border px-2 py-0.5 font-mono text-caption text-fg-muted"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>
          <div className="flex gap-2">
            <Button
              onClick={() => {
                onEdit(faq);
              }}
              aria-label={`Edit: ${faq.question}`}
            >
              Edit
            </Button>
            <Button
              variant="ghost"
              className="text-danger hover:bg-danger-soft hover:text-danger"
              onClick={() => {
                onDelete(faq);
              }}
              aria-label={`Delete: ${faq.question}`}
            >
              Delete
            </Button>
          </div>
        </li>
      ))}
    </ul>
  );
}
