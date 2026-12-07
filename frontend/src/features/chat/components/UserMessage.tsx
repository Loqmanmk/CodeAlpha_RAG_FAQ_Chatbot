export function UserMessage({ text }: { text: string }) {
  return (
    <div className="flex animate-enter justify-end">
      <p className="max-w-[85%] whitespace-pre-line break-words rounded-bubble rounded-tr-sm bg-accent px-4 py-2.5 text-body text-accent-fg shadow-raised sm:max-w-[75%]">
        <span className="sr-only">You: </span>
        {text}
      </p>
    </div>
  );
}
