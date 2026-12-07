import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "./App.tsx";

describe("App", () => {
  it("renders the product name as the main heading", () => {
    render(<App />);
    expect(
      screen.getByRole("heading", { level: 1, name: "Smart FAQ Assistant" }),
    ).toBeInTheDocument();
  });

  it("exposes a main landmark for assistive technology", () => {
    render(<App />);
    expect(screen.getByRole("main")).toBeInTheDocument();
  });
});
