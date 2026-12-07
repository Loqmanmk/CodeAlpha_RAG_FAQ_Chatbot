import { type KeyboardEvent, type Ref, useId, useState } from "react";

import { MESSAGE_MAX_CHARS } from "../../../api/schemas.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { SendIcon } from "../../../components/ui/icons.tsx";
import { COUNTER_VISIBLE_FROM } from "../content.ts";

interface ComposerProps {
  onSend: (text: string) => void;
  busy: boolean;
  offline: boolean;
  ref?: Ref<HTMLTextAreaElement>;
}

/** Message input: Enter sends, Shift+Enter adds a line, grows with its content. */
export function Composer({ onSend, busy, offline, ref }: ComposerProps) {
  const [text, setText] = useState("");
  const hintId = useId();
  const inputId = useId();
  const canSend = text.trim().length > 0 && !busy && !offline;

  const submit = () => {
    if (!canSend) return;
    onSend(text);
    setText("");
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    // isComposing: don't send while an IME (e.g. Japanese input) is still composing.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
      className="mx-auto w-full max-w-chat px-4 pb-4 pt-2 sm:px-6"
    >
      <div className="flex items-end gap-2 rounded-bubble border border-border-strong bg-surface-raised p-2 shadow-raised transition-colors duration-150 focus-within:border-accent">
        <label htmlFor={inputId} className="sr-only">
          Your question
        </label>
        <textarea
          id={inputId}
          ref={ref}
          value={text}
          onChange={(event) => {
            setText(event.target.value);
          }}
          onKeyDown={onKeyDown}
          rows={1}
          maxLength={MESSAGE_MAX_CHARS}
          placeholder="Ask a question…"
          aria-describedby={hintId}
          enterKeyHint="send"
          className="field-sizing-content max-h-40 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 text-body text-fg placeholder:text-fg-muted focus:outline-none"
        />
        <Button
          type="submit"
          variant="primary"
          size="icon"
          disabled={!canSend}
          aria-label="Send message"
        >
          <SendIcon />
        </Button>
      </div>
      <div id={hintId} className="mt-1.5 flex justify-between px-2 text-caption text-fg-muted">
        <span className="hidden sm:inline">Enter to send · Shift + Enter for a new line</span>
        {text.length >= COUNTER_VISIBLE_FROM && (
          <span className="ml-auto font-mono">
            {text.length}/{MESSAGE_MAX_CHARS}
            <span className="sr-only"> characters</span>
          </span>
        )}
      </div>
    </form>
  );
}
