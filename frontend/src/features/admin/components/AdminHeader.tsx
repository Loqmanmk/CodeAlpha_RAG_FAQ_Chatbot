import { Link } from "react-router";

import { Button } from "../../../components/ui/Button.tsx";
import { Boxy } from "../../../components/ui/Boxy.tsx";
import { ThemeToggle } from "../../../components/ui/ThemeToggle.tsx";

interface AdminHeaderProps {
  username: string;
  onSignOut: () => void;
  signingOut: boolean;
}

export function AdminHeader({ username, onSignOut, signingOut }: AdminHeaderProps) {
  return (
    <header className="border-b-2 border-ink bg-surface">
      <div className="mx-auto flex h-16 max-w-5xl items-center gap-3 px-4 sm:px-6">
        <Boxy className="size-10" />
        <div className="min-w-0 flex-1">
          <p className="font-display text-title font-semibold leading-tight">Help Assistant</p>
          <p className="text-caption text-fg-muted">
            Admin · signed in as <span className="font-mono">{username}</span>
          </p>
        </div>
        <Link
          to="/"
          className="hidden h-10 items-center rounded-control px-3 text-small font-medium text-accent-strong hover:bg-surface-sunken sm:inline-flex"
        >
          Open chat
        </Link>
        <ThemeToggle />
        <Button onClick={onSignOut} disabled={signingOut}>
          Sign out
        </Button>
      </div>
    </header>
  );
}
