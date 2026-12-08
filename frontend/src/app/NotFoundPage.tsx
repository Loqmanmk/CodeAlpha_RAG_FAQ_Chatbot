import { Link } from "react-router";

import { Boxy } from "../components/ui/Boxy.tsx";

export function NotFoundPage() {
  return (
    <main className="bg-paper grid min-h-dvh place-items-center px-6 text-center text-fg">
      <div className="flex flex-col items-center">
        <Boxy mood="unsure" className="size-32" />
        <h1 className="mt-6 font-display text-display font-semibold tracking-tight">
          This page doesn't exist
        </h1>
        <p className="mt-2 text-body text-fg-muted">The link may be old or mistyped.</p>
        <Link
          to="/"
          className="sticker sticker-press mt-6 inline-flex h-10 items-center rounded-control bg-accent px-4 text-small font-semibold text-accent-fg hover:bg-accent-hover"
        >
          Back to the assistant
        </Link>
      </div>
    </main>
  );
}
