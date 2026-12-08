import { type ReactNode, useCallback, useMemo, useRef, useState } from "react";

import { ToastContext } from "./useToast.ts";

const TOAST_DURATION_MS = 3000;

interface ToastItem {
  id: number;
  message: string;
}

/** Renders toasts in a polite live region so screen readers announce them. */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(0);

  const show = useCallback((message: string) => {
    const id = nextId.current++;
    setToasts((current) => [...current, { id, message }]);
    window.setTimeout(() => {
      setToasts((current) => current.filter((t) => t.id !== id));
    }, TOAST_DURATION_MS);
  }, []);

  const api = useMemo(() => ({ show }), [show]);

  return (
    <ToastContext value={api}>
      {children}
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-28 z-50 flex flex-col items-center gap-2 px-4"
      >
        {toasts.map((toast) => (
          <p
            key={toast.id}
            className="animate-toast rounded-full border-2 border-ink bg-bubble-user px-4 py-2 text-small font-medium text-bubble-user-fg shadow-raised"
          >
            {toast.message}
          </p>
        ))}
      </div>
    </ToastContext>
  );
}
