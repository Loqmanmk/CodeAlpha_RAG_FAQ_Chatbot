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

/** A row of little boxes for a quick glance, plus the level in words (never colour alone). */
export function ConfidenceMeter({ score }: { score: number }) {
  const level = confidenceLevel(score);
  const filled = filledDots(score);
  return (
    <span className="inline-flex items-center gap-2 text-caption text-fg-muted">
      <span className="flex gap-1" aria-hidden="true">
        {Array.from({ length: METER_DOTS }, (_, i) => (
          <span
            key={i}
            className={cx(
              "size-2.5 rounded-[3px] border-[1.5px] border-ink",
              i < filled ? LEVEL_COLORS[level] : "bg-transparent opacity-40",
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
