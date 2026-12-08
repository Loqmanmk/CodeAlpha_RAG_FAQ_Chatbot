import { useState } from "react";

import { ApiError } from "../../../api/errors.ts";
import {
  ANSWER_MAX,
  type Faq,
  FAQ_CATEGORIES,
  QUESTION_MAX,
  TAGS_MAX,
} from "../../../api/schemas.ts";
import { Button } from "../../../components/ui/Button.tsx";
import { Dialog } from "../../../components/ui/Dialog.tsx";
import { SelectField, TextAreaField, TextField } from "../../../components/ui/Field.tsx";
import { useToast } from "../../../components/ui/useToast.ts";
import { CATEGORY_LABELS } from "../../chat/content.ts";
import {
  EMPTY_FORM,
  type FaqFormErrors,
  type FaqFormValues,
  formFromFaq,
  validateFaqForm,
} from "../faqForm.ts";
import { useSaveFaq } from "../hooks.ts";

interface FaqEditorDialogProps {
  /** null = closed, "new" = create, a FAQ = edit it. */
  target: Faq | "new" | null;
  onClose: () => void;
}

export function FaqEditorDialog({ target, onClose }: FaqEditorDialogProps) {
  const editing = target !== null && target !== "new" ? target : null;
  return (
    <Dialog
      open={target !== null}
      title={editing ? "Edit FAQ" : "New FAQ"}
      description="The assistant starts using your changes as soon as you save."
      onClose={onClose}
    >
      {/* Keyed so the form resets for every FAQ opened. */}
      {target !== null && <FaqForm key={editing?.id ?? "new"} faq={editing} onDone={onClose} />}
    </Dialog>
  );
}

function FaqForm({ faq, onDone }: { faq: Faq | null; onDone: () => void }) {
  const [values, setValues] = useState<FaqFormValues>(faq ? formFromFaq(faq) : EMPTY_FORM);
  const [errors, setErrors] = useState<FaqFormErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const save = useSaveFaq();
  const toast = useToast();

  const set = (field: keyof FaqFormValues) => (value: string) => {
    setValues((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
  };

  const onSubmit = (event: { preventDefault: () => void }) => {
    event.preventDefault();
    setFormError(null);
    const result = validateFaqForm(values);
    if (!result.ok) {
      setErrors(result.errors);
      return;
    }
    save.mutate(faq ? { id: faq.id, input: result.input } : { input: result.input }, {
      onSuccess: () => {
        toast.show("Saved. The assistant now uses this answer.");
        onDone();
      },
      onError: (error) => {
        if (error instanceof ApiError && error.kind === "conflict") {
          setErrors({ question: error.message });
        } else {
          setFormError(error.message);
        }
      },
    });
  };

  return (
    <form noValidate onSubmit={onSubmit} className="space-y-4">
      <TextField
        label="Question"
        value={values.question}
        onChange={(e) => {
          set("question")(e.target.value);
        }}
        maxLength={QUESTION_MAX}
        error={errors.question}
        placeholder="How long does delivery take?"
      />
      <TextAreaField
        label="Answer"
        value={values.answer}
        onChange={(e) => {
          set("answer")(e.target.value);
        }}
        maxLength={ANSWER_MAX}
        error={errors.answer}
        hint="Write it the way you'd say it to a customer."
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField
          label="Category"
          value={values.category}
          onChange={(e) => {
            set("category")(e.target.value);
          }}
          error={errors.category}
        >
          <option value="">Choose…</option>
          {FAQ_CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {CATEGORY_LABELS[category]}
            </option>
          ))}
        </SelectField>
        <TextField
          label="Tags"
          value={values.tags}
          onChange={(e) => {
            set("tags")(e.target.value);
          }}
          error={errors.tags}
          hint={`Comma-separated, up to ${String(TAGS_MAX)}. Words customers use.`}
          placeholder="delivery-time, eta"
        />
      </div>
      {formError && (
        <p role="alert" className="rounded-control bg-danger-soft px-3 py-2 text-small text-fg">
          {formError}
        </p>
      )}
      <div className="flex justify-end gap-2 pt-2">
        <Button onClick={onDone}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save"}
        </Button>
      </div>
    </form>
  );
}
