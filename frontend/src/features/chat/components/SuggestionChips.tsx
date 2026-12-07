import { Chip } from "../../../components/ui/Chip.tsx";

interface SuggestionChipsProps {
  label: string;
  questions: readonly string[];
  onAsk: (question: string) => void;
  disabled?: boolean;
}

/** Clickable questions; clicking one asks it as if the user had typed it. */
export function SuggestionChips({ label, questions, onAsk, disabled }: SuggestionChipsProps) {
  if (questions.length === 0) return null;
  return (
    <div>
      <p className="mb-2 text-caption font-medium text-fg-muted">{label}</p>
      <ul className="flex flex-wrap gap-2" aria-label={label}>
        {questions.map((question) => (
          <li key={question}>
            <Chip
              disabled={disabled}
              onClick={() => {
                onAsk(question);
              }}
            >
              {question}
            </Chip>
          </li>
        ))}
      </ul>
    </div>
  );
}
