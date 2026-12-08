import type { ButtonHTMLAttributes } from "react";

import { cx } from "./cx.ts";

/** A sticker-style pill for suggested questions: lifts on hover, presses in on click. */
export function Chip({ className, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      className={cx(
        "sticker sticker-press cursor-pointer rounded-full bg-surface-raised px-3.5 py-1.5",
        "text-left text-small font-medium text-fg",
        "hover:bg-accent-soft",
        "disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}
