import { cx } from "../../../components/ui/cx.ts";
import {
  asPercent,
  CONFIDENCE_LABELS,
  type ConfidenceLevel,
  confidenceLevel,
  filledDots,
  METER_DOTS,
} from "../confidence.ts";

const LEVEL_COLORS: Record<ConfidenceLevel, string> = {
  strong: "bg-success",
  good: "bg-accent",
  possible: "bg-warning",
};

/** Dots for a quick glance, plus the level in words (never colour alone). */
export function ConfidenceMeter({ score }: { score: number }) {
  const level = confidenceLevel(score);
  const filled = filledDots(score);
  return (
    <span className="inline-flex items-center gap-2 text-caption text-fg-muted">
      <span className="flex gap-0.5" aria-hidden="true">
        {Array.from({ length: METER_DOTS }, (_, i) => (
          <span
            key={i}
            className={cx(
              "size-1.5 rounded-full",
              i < filled ? LEVEL_COLORS[level] : "bg-border-strong",
            )}
          />
        ))}
      </span>
      <span>
        {CONFIDENCE_LABELS[level]} · <span className="font-mono">{asPercent(score)}</span>
      </span>
    </span>
  );
}
