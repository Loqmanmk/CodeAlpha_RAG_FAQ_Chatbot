import { describe, expect, it } from "vitest";

import { EMPTY_FORM, formFromFaq, parseTags, validateFaqForm } from "./faqForm.ts";

const VALID = {
  question: "Do you offer gift wrapping?",
  answer: "Yes, choose Gift wrap at checkout.",
  category: "products" as const,
  tags: "gift-wrap, present",
};

describe("parseTags", () => {
  it("splits, trims, lowercases and de-duplicates", () => {
    expect(parseTags(" Gift-Wrap, present,, gift-wrap ,")).toEqual(["gift-wrap", "present"]);
  });

  it("returns nothing for an empty field", () => {
    expect(parseTags("  ")).toEqual([]);
  });
});

describe("validateFaqForm", () => {
  it("accepts a valid FAQ and returns the API payload", () => {
    expect(validateFaqForm(VALID)).toEqual({
      ok: true,
      input: {
        question: "Do you offer gift wrapping?",
        answer: "Yes, choose Gift wrap at checkout.",
        category: "products",
        tags: ["gift-wrap", "present"],
      },
    });
  });

  it("reports one clear message per invalid field", () => {
    const result = validateFaqForm(EMPTY_FORM);
    expect(result).toEqual({
      ok: false,
      errors: {
        question: "Write at least 5 characters.",
        answer: "Write at least 5 characters.",
        category: "Choose a category.",
      },
    });
  });

  it("trims before checking length", () => {
    const result = validateFaqForm({ ...VALID, question: "   Hi?   " });
    expect(result.ok).toBe(false);
  });

  it.each([
    ["has space", "lowercase letters, numbers and hyphens"],
    ["x", "at least 2 characters"],
    [Array.from({ length: 11 }, (_, i) => `tag${String(i)}`).join(","), "at most 10 tags"],
  ])("rejects tags %j", (tags, message) => {
    const result = validateFaqForm({ ...VALID, tags });
    expect(result.ok).toBe(false);
    expect(!result.ok && result.errors.tags).toContain(message);
  });

  it("rejects an answer over the limit", () => {
    const result = validateFaqForm({ ...VALID, answer: "x".repeat(2001) });
    expect(!result.ok && result.errors.answer).toBe("Keep it under 2000 characters.");
  });
});

describe("formFromFaq", () => {
  it("fills the form from a stored FAQ", () => {
    const faq = {
      id: 3,
      question: "Q?",
      answer: "A.",
      category: "orders" as const,
      tags: ["a", "b"],
    };
    expect(formFromFaq(faq)).toEqual({
      question: "Q?",
      answer: "A.",
      category: "orders",
      tags: "a, b",
    });
  });
});
