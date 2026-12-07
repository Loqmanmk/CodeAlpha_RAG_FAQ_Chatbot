import { Button } from "../../../components/ui/Button.tsx";
import { LogoMark, NewChatIcon } from "../../../components/ui/icons.tsx";
import { ThemeToggle } from "../../../components/ui/ThemeToggle.tsx";

interface ChatHeaderProps {
  onNewChat: () => void;
  canReset: boolean;
}

export function ChatHeader({ onNewChat, canReset }: ChatHeaderProps) {
  return (
    <header className="shrink-0 border-b border-border bg-surface/90 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-5xl items-center gap-3 px-4 sm:px-6">
        <LogoMark />
        <div className="min-w-0 flex-1">
          <h1 className="text-body font-semibold leading-tight">Help Assistant</h1>
          <p className="hidden text-caption text-fg-muted sm:block">Answers from our help center</p>
        </div>
        <ThemeToggle />
        <Button onClick={onNewChat} disabled={!canReset} aria-label="Start a new chat">
          <NewChatIcon className="size-4" />
          <span className="hidden sm:inline" aria-hidden="true">
            New chat
          </span>
        </Button>
      </div>
    </header>
  );
}
