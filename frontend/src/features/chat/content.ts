import type { FaqCategory } from "../../api/schemas.ts";

/** UX copy and fixed content for the chat screen, kept out of components. */

// Each starter was checked against the live API and lands on its FAQ with >= 80% confidence.
// ("Where is my order?" was dropped: retrieval matched it to "How do I place an order?".)
export const STARTER_QUESTIONS = [
  "How can I track my order?",
  "How do I return an item?",
  "How much does shipping cost?",
  "Which payment methods do you accept?",
] as const;

export const CATEGORY_LABELS: Record<FaqCategory, string> = {
  orders: "Orders",
  shipping: "Shipping",
  returns: "Returns",
  payments: "Payments",
  account: "Account",
  products: "Products",
  promotions: "Promotions",
  privacy: "Privacy",
  support: "Support",
};

/** After this long, the typing indicator adds a reassuring "still looking" line. */
export const SLOW_RESPONSE_MS = 5000;
/** The character counter appears once the message gets close to the limit. */
export const COUNTER_VISIBLE_FROM = 400;
/** After a 429, retry is enabled again after this delay. */
export const RATE_LIMIT_COOLDOWN_MS = 3000;
