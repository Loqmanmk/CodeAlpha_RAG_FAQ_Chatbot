export function UserMessage({ text }: { text: string }) {
  return (
    <div className="flex animate-pop justify-end">
      <p className="sticker max-w-[85%] whitespace-pre-line break-words rounded-bubble rounded-br-sm bg-bubble-user px-4 py-2.5 text-body text-bubble-user-fg sm:max-w-[75%]">
        <span className="sr-only">You: </span>
        {text}
      </p>
    </div>
  );
}
