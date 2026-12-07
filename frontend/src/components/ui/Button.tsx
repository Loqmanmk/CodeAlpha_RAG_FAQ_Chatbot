import type { ButtonHTMLAttributes } from "react";

import { cx } from "./cx.ts";

type Variant = "primary" | "secondary" | "ghost";
type Size = "md" | "icon";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-accent-fg hover:bg-accent-hover shadow-raised",
  secondary: "bg-surface-raised text-fg border border-border hover:border-border-strong",
  ghost: "text-fg-muted hover:text-fg hover:bg-surface-sunken",
};

const SIZES: Record<Size, string> = {
  md: "h-10 gap-2 px-4 text-small",
  icon: "size-10",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export function Button({
  variant = "secondary",
  size = "md",
  type = "button",
  className,
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cx(
        "inline-flex shrink-0 cursor-pointer items-center justify-center rounded-control font-medium",
        "transition-colors duration-150 ease-out-soft",
        "disabled:cursor-not-allowed disabled:opacity-50",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
}
