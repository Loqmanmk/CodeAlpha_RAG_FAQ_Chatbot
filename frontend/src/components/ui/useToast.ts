import { createContext, use } from "react";

export interface ToastApi {
  show: (message: string) => void;
}

export const ToastContext = createContext<ToastApi | null>(null);

/** Show a short confirmation ("Answer copied"). */
export function useToast(): ToastApi {
  const api = use(ToastContext);
  if (!api) throw new Error("useToast must be used inside <ToastProvider>");
  return api;
}
