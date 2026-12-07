import { useEffect, useRef } from "react";

import type { ChatMessage } from "../useChat.ts";
import { BotAnswer } from "./BotAnswer.tsx";
import { BotError } from "./BotError.tsx";
import { TypingIndicator } from "./TypingIndicator.tsx";
import { UserMessage } from "./UserMessage.tsx";

interface MessageListProps {
  messages: ChatMessage[];
  isSending: boolean;
  onAsk: (question: string) => void;
  onRetry: (messageId: string) => void;
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** The conversation, announced to screen readers as it grows, kept scrolled to the end. */
export function MessageList({ messages, isSending, onAsk, onRetry }: MessageListProps) {
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({
      block: "end",
      behavior: prefersReducedMotion() ? "auto" : "smooth",
    });
  }, [messages.length, isSending]);

  return (
    <div className="mx-auto w-full max-w-chat space-y-5 px-4 py-6 sm:px-6">
      <ol role="log" aria-live="polite" aria-label="Conversation" className="space-y-5">
        {messages.map((message) => (
          <li key={message.id}>
            {message.role === "user" ? (
              <UserMessage text={message.text} />
            ) : message.kind === "answer" ? (
              <BotAnswer response={message.response} onAsk={onAsk} busy={isSending} />
            ) : (
              <BotError
                error={message.error}
                busy={isSending}
                onRetry={() => {
                  onRetry(message.id);
                }}
              />
            )}
          </li>
        ))}
      </ol>
      {isSending && <TypingIndicator />}
      <div ref={end} />
    </div>
  );
}
