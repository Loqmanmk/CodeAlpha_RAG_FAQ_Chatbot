import type { ButtonHTMLAttributes } from "react";

import { cx } from "./cx.ts";

type Variant = "primary" | "secondary" | "ghost";
type Size = "md" | "icon";

// Primary and secondary are pressable stickers; ghost stays flat for quiet toolbar actions.
const VARIANTS: Record<Variant, string> = {
  primary: "sticker sticker-press bg-accent text-accent-fg hover:bg-accent-hover",
  secondary: "sticker sticker-press bg-surface-raised text-fg hover:bg-surface-sunken",
  ghost: "text-fg-muted transition-colors duration-150 hover:bg-surface-sunken hover:text-fg",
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
        "inline-flex shrink-0 cursor-pointer items-center justify-center rounded-control font-semibold",
        "disabled:cursor-not-allowed disabled:opacity-50",
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  );
}
