import { Link } from "react-router";

import { Button } from "../../../components/ui/Button.tsx";
import { LogoMark } from "../../../components/ui/icons.tsx";
import { ThemeToggle } from "../../../components/ui/ThemeToggle.tsx";

interface AdminHeaderProps {
  username: string;
  onSignOut: () => void;
  signingOut: boolean;
}

export function AdminHeader({ username, onSignOut, signingOut }: AdminHeaderProps) {
  return (
    <header className="border-b border-border bg-surface/90 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-5xl items-center gap-3 px-4 sm:px-6">
        <LogoMark />
        <div className="min-w-0 flex-1">
          <p className="text-body font-semibold leading-tight">Help Assistant</p>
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
