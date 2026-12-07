import { OfflineIcon } from "../../../components/ui/icons.tsx";

export function OfflineBanner() {
  return (
    <div role="status" className="shrink-0 border-b border-warning/30 bg-warning-soft">
      <p className="mx-auto flex max-w-chat items-center gap-2 px-4 py-2 text-small text-fg sm:px-6">
        <OfflineIcon className="size-4 shrink-0 text-warning" />
        You're offline. Messages will work again when you reconnect.
      </p>
    </div>
  );
}
