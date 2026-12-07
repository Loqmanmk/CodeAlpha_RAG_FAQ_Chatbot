import { describe, expect, it } from "vitest";

import { asPercent, confidenceLevel, filledDots } from "./confidence.ts";

describe("confidence", () => {
  it.each([
    [0.92, "strong"],
    [0.75, "strong"],
    [0.6, "good"],
    [0.45, "possible"],
  ])("%f is a %s match", (score, level) => {
    expect(confidenceLevel(score)).toBe(level);
  });

  it.each([
    [0, 1],
    [0.45, 2],
    [0.92, 5],
    [1, 5],
  ])("%f fills %i dots", (score, dots) => {
    expect(filledDots(score)).toBe(dots);
  });

  it("formats a percentage", () => {
    expect(asPercent(0.9234)).toBe("92%");
  });
});
