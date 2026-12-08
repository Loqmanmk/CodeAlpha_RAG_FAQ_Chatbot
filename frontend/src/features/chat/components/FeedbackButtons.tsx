import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { sendFeedback } from "../../../api/client.ts";
import { ApiError } from "../../../api/errors.ts";
import { cx } from "../../../components/ui/cx.ts";
import { ThumbDownIcon, ThumbUpIcon } from "../../../components/ui/icons.tsx";
import { useToast } from "../../../components/ui/useToast.ts";

type Vote = "up" | "down";

const BUTTON =
  "inline-flex size-8 cursor-pointer items-center justify-center rounded-control text-fg-muted " +
  "transition-colors duration-150 hover:bg-surface-sunken hover:text-fg " +
  "disabled:cursor-not-allowed disabled:opacity-50";

/** "Was this helpful?" with thumbs up/down. Voting again changes the vote. */
export function FeedbackButtons({ messageId }: { messageId: string }) {
  const [vote, setVote] = useState<Vote | null>(null);
  const toast = useToast();
  const feedback = useMutation({
    mutationFn: (helpful: boolean) => sendFeedback(messageId, helpful),
  });

  const rate = (next: Vote) => {
    if (next === vote || feedback.isPending) return;
    const previous = vote;
    setVote(next); // optimistic: the button reacts at once
    feedback.mutate(next === "up", {
      onError: (error) => {
        setVote(previous);
        toast.show(
          error instanceof ApiError && error.kind === "reply_expired"
            ? error.message
            : "Couldn't send your feedback. Please try again.",
        );
      },
    });
  };

  return (
    <div className="flex items-center gap-1 text-caption text-fg-muted">
      <span className="mr-1">{vote ? "Thanks for your feedback" : "Was this helpful?"}</span>
      <button
        type="button"
        aria-label="Helpful"
        aria-pressed={vote === "up"}
        className={cx(BUTTON, vote === "up" && "bg-accent-soft text-accent-strong")}
        onClick={() => {
          rate("up");
        }}
      >
        <ThumbUpIcon className="size-4" />
      </button>
      <button
        type="button"
        aria-label="Not helpful"
        aria-pressed={vote === "down"}
        className={cx(BUTTON, vote === "down" && "bg-danger-soft text-danger")}
        onClick={() => {
          rate("down");
        }}
      >
        <ThumbDownIcon className="size-4" />
      </button>
      <span role="status" className="sr-only">
        {vote ? "Feedback sent" : ""}
      </span>
    </div>
  );
}
