import { cx } from "./cx.ts";

/** Placeholder block while content loads (pulses unless reduced motion is on). */
export function Skeleton({ className }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cx("block animate-pulse rounded-control bg-surface-sunken", className)}
    />
  );
}
