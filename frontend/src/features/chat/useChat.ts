import { useMutation } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";

import { streamChatMessage } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import type { ChatResponse } from "../../api/schemas.ts";

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | { id: string; role: "assistant"; kind: "answer"; question: string; response: ChatResponse }
  | { id: string; role: "assistant"; kind: "error"; question: string; error: ApiError };

interface AskVariables {
  question: string;
  sessionId: string;
  signal: AbortSignal;
  onToken: (text: string) => void;
}

const newId = () => crypto.randomUUID();

/**
 * Conversation state and actions for the chat screen.
 *
 * Components stay presentational: they render ``messages`` (plus ``draft``,
 * the answer being written) and call ``send`` / ``retry`` / ``reset``. A new
 * chat aborts any request in flight, so a late answer can never land in the
 * fresh conversation.
 */
export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sessionId, setSessionId] = useState(newId);
  const inFlight = useRef<AbortController | null>(null);

  const mutation = useMutation({
    mutationFn: ({ question, sessionId: session, signal, onToken }: AskVariables) =>
      streamChatMessage({ message: question, session_id: session }, { signal, onToken }),
  });
  const { mutateAsync, reset: resetMutation, isPending } = mutation;

  const ask = useCallback(
    async (question: string) => {
      const controller = new AbortController();
      inFlight.current = controller;
      setDraft("");
      const onToken = (text: string) => {
        if (!controller.signal.aborted) setDraft((current) => current + text);
      };
      try {
        const response = await mutateAsync({
          question,
          sessionId,
          signal: controller.signal,
          onToken,
        });
        if (controller.signal.aborted) return;
        // The final reply replaces the draft (it may differ, e.g. after a fallback).
        setMessages((current) => [
          ...current,
          { id: newId(), role: "assistant", kind: "answer", question, response },
        ]);
      } catch (error) {
        if (controller.signal.aborted) return;
        const apiError = error instanceof ApiError ? error : new ApiError("unexpected");
        setMessages((current) => [
          ...current,
          { id: newId(), role: "assistant", kind: "error", question, error: apiError },
        ]);
      } finally {
        if (!controller.signal.aborted) setDraft("");
      }
    },
    [mutateAsync, sessionId],
  );

  const send = useCallback(
    (text: string) => {
      const question = text.trim();
      if (!question || isPending) return;
      setMessages((current) => [...current, { id: newId(), role: "user", text: question }]);
      void ask(question);
    },
    [ask, isPending],
  );

  const retry = useCallback(
    (errorMessageId: string) => {
      const failed = messages.find((m) => m.id === errorMessageId);
      if (failed?.role !== "assistant" || failed.kind !== "error" || isPending) return;
      setMessages((current) => current.filter((m) => m.id !== errorMessageId));
      void ask(failed.question);
    },
    [ask, isPending, messages],
  );

  const reset = useCallback(() => {
    inFlight.current?.abort();
    resetMutation();
    setMessages([]);
    setDraft("");
    setSessionId(newId());
  }, [resetMutation]);

  return { messages, draft, isSending: isPending, send, retry, reset };
}
