export type ConfidenceLevel = "strong" | "good" | "possible";

const STRONG_FROM = 0.75;
const GOOD_FROM = 0.6;
export const METER_DOTS = 5;

export const CONFIDENCE_LABELS: Record<ConfidenceLevel, string> = {
  strong: "Strong match",
  good: "Good match",
  possible: "Possible match",
};

/** Bucket a 0-1 score so it is shown in words, not as a bare number. */
export function confidenceLevel(score: number): ConfidenceLevel {
  if (score >= STRONG_FROM) return "strong";
  if (score >= GOOD_FROM) return "good";
  return "possible";
}

/** Filled dots on the meter: at least one, at most five. */
export function filledDots(score: number): number {
  return Math.min(METER_DOTS, Math.max(1, Math.round(score * METER_DOTS)));
}

/** 0.9234 -> "92%". */
export function asPercent(score: number): string {
  return `${String(Math.round(score * 100))}%`;
}

/** How Boxy looks next to a reply: pleased when sure, puzzled when it must guess. */
export function replyMood(isFallback: boolean, score: number): "happy" | "idle" | "unsure" {
  if (isFallback) return "unsure";
  return confidenceLevel(score) === "possible" ? "idle" : "happy";
}
