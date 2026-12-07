import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderApp } from "./test/utils.tsx";

describe("routing", () => {
  it("serves the chat at /", () => {
    renderApp("/");
    expect(screen.getByRole("heading", { level: 1, name: "Help Assistant" })).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
  });

  it("shows a helpful 404 with a way back", async () => {
    const { user } = renderApp("/nope");
    expect(screen.getByRole("heading", { name: "This page doesn't exist" })).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Back to the assistant" }));

    expect(screen.getByRole("heading", { name: "Hi! How can we help?" })).toBeInTheDocument();
  });
});

describe("theme", () => {
  it("toggles dark mode and remembers the choice", async () => {
    const { user } = renderApp();

    await user.click(screen.getByRole("button", { name: "Switch to dark theme" }));

    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("theme")).toBe("dark");
    await user.click(screen.getByRole("button", { name: "Switch to light theme" }));
    expect(document.documentElement.dataset.theme).toBe("light");
  });
});
