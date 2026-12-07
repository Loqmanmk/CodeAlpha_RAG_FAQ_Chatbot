import type { ButtonHTMLAttributes } from "react";

import { cx } from "./cx.ts";

/** A pill-shaped button for suggested questions. */
export function Chip({ className, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      className={cx(
        "cursor-pointer rounded-full border border-border bg-surface-raised px-3 py-1.5",
        "text-left text-small text-accent-strong",
        "transition-colors duration-150 ease-out-soft",
        "hover:border-accent hover:bg-accent-soft",
        "disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}
