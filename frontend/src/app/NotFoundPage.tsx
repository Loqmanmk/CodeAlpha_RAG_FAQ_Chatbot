import { Link } from "react-router";

import { LogoMark } from "../components/ui/icons.tsx";

export function NotFoundPage() {
  return (
    <main className="grid min-h-dvh place-items-center bg-surface px-6 text-center text-fg">
      <div className="flex flex-col items-center">
        <LogoMark className="size-12" />
        <h1 className="mt-6 text-heading font-semibold tracking-tight">This page doesn't exist</h1>
        <p className="mt-2 text-body text-fg-muted">The link may be old or mistyped.</p>
        <Link
          to="/"
          className="mt-6 inline-flex h-10 items-center rounded-control bg-accent px-4 text-small font-medium text-accent-fg shadow-raised transition-colors duration-150 hover:bg-accent-hover"
        >
          Back to the assistant
        </Link>
      </div>
    </main>
  );
}
