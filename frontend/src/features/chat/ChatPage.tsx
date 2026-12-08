import { useRef } from "react";

import { useToast } from "../../components/ui/useToast.ts";
import { useOnlineStatus } from "../../hooks/useOnlineStatus.ts";
import { ChatHeader } from "./components/ChatHeader.tsx";
import { Composer } from "./components/Composer.tsx";
import { EmptyState } from "./components/EmptyState.tsx";
import { MessageList } from "./components/MessageList.tsx";
import { OfflineBanner } from "./components/OfflineBanner.tsx";
import { useChat } from "./useChat.ts";

/** Chat screen: layout and wiring only; behaviour lives in useChat. */
export function ChatPage() {
  const { messages, draft, isSending, send, retry, reset } = useChat();
  const online = useOnlineStatus();
  const toast = useToast();
  const input = useRef<HTMLTextAreaElement>(null);

  // Chips ask on the user's behalf; focus returns to the input for a follow-up.
  const ask = (question: string) => {
    send(question);
    input.current?.focus();
  };

  const newChat = () => {
    reset();
    toast.show("Started a new conversation");
    input.current?.focus();
  };

  return (
    <div className="flex h-dvh flex-col bg-surface text-fg">
      <ChatHeader onNewChat={newChat} canReset={messages.length > 0} />
      {!online && <OfflineBanner />}
      <main className="bg-paper flex-1 overflow-y-auto">
        {messages.length === 0 && !isSending ? (
          <div className="mx-auto max-w-chat px-4 sm:px-6">
            <EmptyState onAsk={ask} />
          </div>
        ) : (
          <MessageList
            messages={messages}
            isSending={isSending}
            draft={draft}
            onAsk={ask}
            onRetry={retry}
          />
        )}
      </main>
      <div className="shrink-0 border-t-2 border-ink bg-surface pb-[env(safe-area-inset-bottom)]">
        <Composer ref={input} onSend={send} busy={isSending} offline={!online} />
      </div>
    </div>
  );
}
