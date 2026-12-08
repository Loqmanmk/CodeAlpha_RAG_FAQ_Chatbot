import { type Faq, type FaqCategory, type FaqInput, faqInputSchema } from "../../api/schemas.ts";

/** What the editor form holds: raw strings, exactly as typed. */
export interface FaqFormValues {
  question: string;
  answer: string;
  category: FaqCategory | "";
  tags: string; // comma-separated
}

export type FaqFormErrors = Partial<Record<keyof FaqFormValues, string>>;

export const EMPTY_FORM: FaqFormValues = { question: "", answer: "", category: "", tags: "" };

export function formFromFaq(faq: Faq): FaqFormValues {
  return {
    question: faq.question,
    answer: faq.answer,
    category: faq.category,
    tags: faq.tags.join(", "),
  };
}

/** "Gift-Wrap, present,, gift-wrap" -> ["gift-wrap", "present"] */
export function parseTags(raw: string): string[] {
  const tags = raw
    .split(",")
    .map((tag) => tag.trim().toLowerCase())
    .filter(Boolean);
  return [...new Set(tags)];
}

/**
 * Validate with the same rules as the server; return the API payload or one
 * message per field (the first problem found, which is what users fix first).
 */
export function validateFaqForm(
  values: FaqFormValues,
): { ok: true; input: FaqInput } | { ok: false; errors: FaqFormErrors } {
  const result = faqInputSchema.safeParse({
    question: values.question,
    answer: values.answer,
    category: values.category === "" ? undefined : values.category,
    tags: parseTags(values.tags),
  });
  if (result.success) return { ok: true, input: result.data };

  const errors: FaqFormErrors = {};
  for (const issue of result.error.issues) {
    const field = issue.path[0] as keyof FaqFormValues;
    errors[field] ??= issue.message;
  }
  return { ok: false, errors };
}
