import { type ReactNode, useEffect, useId, useRef } from "react";

interface DialogProps {
  open: boolean;
  title: string;
  description?: string;
  onClose: () => void;
  children: ReactNode;
}

/**
 * Modal built on the native <dialog>: the browser traps focus, makes the page
 * behind it inert, closes on Escape and restores focus to the opener.
 */
export function Dialog({ open, title, description, onClose, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onClose={onClose}
      className="m-auto w-[min(100%-2rem,36rem)] rounded-bubble border-2 border-ink bg-surface-raised p-0 text-fg shadow-overlay backdrop:bg-ink/40 backdrop:backdrop-blur-[2px] open:animate-pop"
    >
      {open && (
        <div className="space-y-5 p-6">
          <header className="space-y-1">
            <h2 id={titleId} className="font-display text-title font-semibold">
              {title}
            </h2>
            {description && (
              <p id={descriptionId} className="text-small text-fg-muted">
                {description}
              </p>
            )}
          </header>
          {children}
        </div>
      )}
    </dialog>
  );
}
