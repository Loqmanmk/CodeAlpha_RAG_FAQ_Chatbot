import { z } from "zod";

/** Mirrors the backend limits so invalid input is caught before any request. */
export const MESSAGE_MAX_CHARS = 500;

export const FAQ_CATEGORIES = [
  "orders",
  "shipping",
  "returns",
  "payments",
  "account",
  "products",
  "promotions",
  "privacy",
  "support",
] as const;

export const chatRequestSchema = z.object({
  message: z.string().trim().min(1).max(MESSAGE_MAX_CHARS),
  session_id: z
    .string()
    .regex(/^[A-Za-z0-9_-]{8,64}$/)
    .optional(),
});

export const sourceSchema = z.object({
  id: z.number().int().positive(),
  question: z.string(),
  category: z.enum(FAQ_CATEGORIES),
  score: z.number().min(0).max(1),
  retriever: z.string(),
});

export const chatResponseSchema = z.object({
  answer: z.string(),
  confidence: z.number().min(0).max(1),
  sources: z.array(sourceSchema),
  suggestions: z.array(z.string()),
  is_fallback: z.boolean(),
  mode: z.enum(["extractive", "rag"]),
  message_id: z.string(),
});

export const errorResponseSchema = z.object({
  error: z.object({ code: z.string(), message: z.string() }),
});

export type ChatRequest = z.infer<typeof chatRequestSchema>;
export type ChatResponse = z.infer<typeof chatResponseSchema>;
export type Source = z.infer<typeof sourceSchema>;
export type FaqCategory = (typeof FAQ_CATEGORIES)[number];

// ------------------------------------------------------------------ FAQs (admin)

/** Same limits as the backend, so the form catches mistakes before saving. */
export const QUESTION_MIN = 5;
export const QUESTION_MAX = 300;
export const ANSWER_MIN = 5;
export const ANSWER_MAX = 2000;
export const TAGS_MAX = 10;
const TAG_PATTERN = /^[a-z0-9][a-z0-9-]*$/;
const TAG_MIN = 2;
const TAG_MAX = 30;

export const faqSchema = z.object({
  id: z.number().int().positive(),
  question: z.string(),
  answer: z.string(),
  category: z.enum(FAQ_CATEGORIES),
  tags: z.array(z.string()),
});
export const faqListSchema = z.array(faqSchema);

export const faqInputSchema = z.object({
  question: z
    .string()
    .trim()
    .min(QUESTION_MIN, `Write at least ${String(QUESTION_MIN)} characters.`)
    .max(QUESTION_MAX, `Keep it under ${String(QUESTION_MAX)} characters.`),
  answer: z
    .string()
    .trim()
    .min(ANSWER_MIN, `Write at least ${String(ANSWER_MIN)} characters.`)
    .max(ANSWER_MAX, `Keep it under ${String(ANSWER_MAX)} characters.`),
  category: z.enum(FAQ_CATEGORIES, { error: "Choose a category." }),
  tags: z
    .array(
      z
        .string()
        .min(TAG_MIN, "Tags need at least 2 characters.")
        .max(TAG_MAX, `Tags must be under ${String(TAG_MAX)} characters.`)
        .regex(TAG_PATTERN, "Tags use lowercase letters, numbers and hyphens only."),
    )
    .max(TAGS_MAX, `Use at most ${String(TAGS_MAX)} tags.`),
});

export const sessionSchema = z.object({ username: z.string(), role: z.literal("admin") });

export type Faq = z.infer<typeof faqSchema>;
export type FaqInput = z.infer<typeof faqInputSchema>;
export type Session = z.infer<typeof sessionSchema>;

// ------------------------------------------------------------------ feedback

export const feedbackSummarySchema = z.object({
  total: z.number().int().nonnegative(),
  helpful: z.number().int().nonnegative(),
  helpful_rate: z.number().min(0).max(1).nullable(),
  most_unhelpful: z.array(
    z.object({
      faq_id: z.number().int().positive(),
      question: z.string().nullable(),
      helpful: z.number().int().nonnegative(),
      unhelpful: z.number().int().nonnegative(),
    }),
  ),
});

export type FeedbackSummary = z.infer<typeof feedbackSummarySchema>;
