import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Faq } from "../../api/schemas.ts";
import { mockApi, renderApp } from "../../test/utils.tsx";

const FAQS: Faq[] = [
  {
    id: 1,
    question: "How can I track my order?",
    answer: "Go to My Account.",
    category: "orders",
    tags: ["tracking"],
  },
  {
    id: 2,
    question: "What is your return policy?",
    answer: "30 days.",
    category: "returns",
    tags: [],
  },
];
const SESSION = { username: "admin", role: "admin" };
const NO_RATINGS = { total: 0, helpful: 0, helpful_rate: null, most_unhelpful: [] };
const signedIn = () => ({ body: SESSION });
const signedOut = () => ({
  status: 401,
  body: { error: { code: "authentication_required", message: "x" } },
});

describe("access control", () => {
  it("sends signed-out visitors to the sign-in page", async () => {
    mockApi({ "GET /auth/me": signedOut });
    renderApp("/admin");
    expect(await screen.findByRole("heading", { name: "Admin sign in" })).toBeInTheDocument();
  });

  it("checks required fields before calling the server", async () => {
    const { calls } = mockApi({ "GET /auth/me": signedOut });
    const { user } = renderApp("/admin/login");

    await user.click(await screen.findByRole("button", { name: "Sign in" }));

    expect(screen.getByText("Enter your username.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(screen.getByLabelText("Username")).toHaveAttribute("aria-invalid", "true");
    expect(calls.filter((c) => c.path === "/auth/login")).toHaveLength(0);
  });

  it("explains wrong credentials", async () => {
    mockApi({
      "GET /auth/me": signedOut,
      "POST /auth/login": () => ({
        status: 401,
        body: { error: { code: "invalid_credentials", message: "x" } },
      }),
    });
    const { user } = renderApp("/admin/login");

    await user.type(await screen.findByLabelText("Username"), "admin");
    await user.type(screen.getByLabelText("Password"), "nope");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Wrong username or password.");
  });

  it("signs in and lands on the FAQ list", async () => {
    let signed = false;
    const { calls } = mockApi({
      "GET /auth/me": () => (signed ? signedIn() : signedOut()),
      "POST /auth/login": () => {
        signed = true;
        return { status: 204 };
      },
      "GET /faqs": () => ({ body: FAQS }),
    });
    const { user } = renderApp("/admin/login");

    await user.type(await screen.findByLabelText("Username"), "admin");
    await user.type(screen.getByLabelText("Password"), "secret-password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("How can I track my order?")).toBeInTheDocument();
    expect(calls.find((c) => c.path === "/auth/login")?.body).toEqual({
      username: "admin",
      password: "secret-password",
    });
  });
});

describe("managing FAQs", () => {
  function signedInApi(extra: Parameters<typeof mockApi>[0] = {}) {
    return mockApi({
      "GET /auth/me": signedIn,
      "GET /faqs": () => ({ body: FAQS }),
      "GET /feedback/summary": () => ({ body: NO_RATINGS }),
      ...extra,
    });
  }

  it("lists FAQs with category and tags", async () => {
    signedInApi();
    renderApp("/admin");
    const list = within(await screen.findByRole("list", { name: "FAQs" }));
    expect(list.getAllByRole("listitem")).toHaveLength(2);
    expect(list.getByText("Orders")).toBeInTheDocument();
    expect(list.getByText("tracking")).toBeInTheDocument();
    expect(screen.getByText("2 shown")).toBeInTheDocument();
  });

  it("searches and filters through the API", async () => {
    const { calls } = signedInApi({ "GET /faqs?q=paypal&category=payments": () => ({ body: [] }) });
    const { user } = renderApp("/admin");
    await screen.findByRole("list", { name: "FAQs" });

    await user.selectOptions(screen.getByLabelText("Filter by category"), "payments");
    await user.type(screen.getByLabelText("Search FAQs"), "paypal");

    expect(await screen.findByText("No FAQs match your search")).toBeInTheDocument();
    expect(calls.some((c) => c.path === "/faqs?q=paypal&category=payments")).toBe(true);
  });

  it("validates the editor before saving", async () => {
    const { calls } = signedInApi();
    const { user } = renderApp("/admin");
    await user.click(await screen.findByRole("button", { name: "New FAQ" }));

    const dialog = within(screen.getByRole("dialog", { name: "New FAQ" }));
    await user.type(dialog.getByLabelText("Question"), "Hi?");
    await user.type(dialog.getByLabelText("Tags"), "Has Space");
    await user.click(dialog.getByRole("button", { name: "Save" }));

    // The error is announced with its field, not just shown nearby.
    expect(dialog.getByLabelText("Question")).toHaveAccessibleDescription(
      "Write at least 5 characters.",
    );
    expect(dialog.getByLabelText("Question")).toHaveAttribute("aria-invalid", "true");
    expect(dialog.getByText("Choose a category.")).toBeInTheDocument();
    expect(dialog.getByText(/lowercase letters, numbers and hyphens/)).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);

    // Fixing a field clears its error.
    await user.type(dialog.getByLabelText("Question"), " Do you gift wrap?");
    expect(dialog.getByLabelText("Question")).not.toHaveAttribute("aria-invalid");
  });

  it("creates a FAQ, confirms, and refreshes the list", async () => {
    const created: Faq = {
      id: 3,
      question: "Do you offer gift wrapping?",
      answer: "Yes, at checkout.",
      category: "products",
      tags: ["gift-wrap"],
    };
    let listCalls = 0;
    const { calls } = mockApi({
      "GET /auth/me": signedIn,
      "GET /faqs": () => {
        listCalls += 1;
        return { body: listCalls > 1 ? [...FAQS, created] : FAQS };
      },
      "POST /faqs": () => ({ status: 201, body: created }),
    });
    const { user } = renderApp("/admin");
    await user.click(await screen.findByRole("button", { name: "New FAQ" }));

    const dialog = within(screen.getByRole("dialog", { name: "New FAQ" }));
    await user.type(dialog.getByLabelText("Question"), "Do you offer gift wrapping?");
    await user.type(dialog.getByLabelText("Answer"), "Yes, at checkout.");
    await user.selectOptions(dialog.getByLabelText("Category"), "products");
    await user.type(dialog.getByLabelText("Tags"), "Gift-Wrap, gift-wrap");
    await user.click(dialog.getByRole("button", { name: "Save" }));

    expect(
      await screen.findByText("Saved. The assistant now uses this answer."),
    ).toBeInTheDocument();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({
      question: "Do you offer gift wrapping?",
      answer: "Yes, at checkout.",
      category: "products",
      tags: ["gift-wrap"],
    });
    expect(await screen.findByText("Do you offer gift wrapping?")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("edits a FAQ and shows a duplicate question on the right field", async () => {
    signedInApi({
      "PUT /faqs/1": () => ({
        status: 409,
        body: { error: { code: "duplicate_question", message: "x" } },
      }),
    });
    const { user } = renderApp("/admin");
    await user.click(
      await screen.findByRole("button", { name: "Edit: How can I track my order?" }),
    );

    const dialog = within(screen.getByRole("dialog", { name: "Edit FAQ" }));
    const question = dialog.getByLabelText("Question");
    expect(question).toHaveValue("How can I track my order?");
    expect(dialog.getByLabelText("Tags")).toHaveValue("tracking");

    await user.clear(question);
    await user.type(question, "What is your return policy?");
    await user.click(dialog.getByRole("button", { name: "Save" }));

    expect(await dialog.findByText("A FAQ with this question already exists.")).toBeInTheDocument();
    expect(question).toHaveAttribute("aria-invalid", "true");
  });

  it("asks for confirmation, naming the FAQ, before deleting", async () => {
    const { calls } = signedInApi({ "DELETE /faqs/2": () => ({ status: 204 }) });
    const { user } = renderApp("/admin");
    await user.click(
      await screen.findByRole("button", { name: "Delete: What is your return policy?" }),
    );

    const dialog = within(screen.getByRole("dialog", { name: "Delete this FAQ?" }));
    expect(dialog.getByText("What is your return policy?")).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "DELETE")).toHaveLength(0);

    await user.click(dialog.getByRole("button", { name: "Delete" }));

    expect(
      await screen.findByText("FAQ deleted. The assistant no longer uses it."),
    ).toBeInTheDocument();
    expect(calls.filter((c) => c.method === "DELETE").map((c) => c.path)).toEqual(["/faqs/2"]);
  });

  it("returns to sign-in when the session expires during an edit", async () => {
    signedInApi({ "DELETE /faqs/1": signedOut });
    const { user } = renderApp("/admin");
    await user.click(
      await screen.findByRole("button", { name: "Delete: How can I track my order?" }),
    );
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete" }));

    expect(await screen.findByRole("heading", { name: "Admin sign in" })).toBeInTheDocument();
  });

  it("shows an error with retry when the list fails to load", async () => {
    let fail = true;
    mockApi({
      "GET /auth/me": signedIn,
      "GET /faqs": () => (fail ? { status: 500, body: {} } : { body: FAQS }),
    });
    const { user } = renderApp("/admin");

    const retry = await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 });
    fail = false;
    await user.click(retry);

    expect(await screen.findByText("How can I track my order?")).toBeInTheDocument();
  });

  it("signs out", async () => {
    const { calls } = signedInApi({ "POST /auth/logout": () => ({ status: 204 }) });
    const { user } = renderApp("/admin");
    await user.click(await screen.findByRole("button", { name: "Sign out" }));

    expect(await screen.findByRole("heading", { name: "Admin sign in" })).toBeInTheDocument();
    await waitFor(() => {
      expect(calls.some((c) => c.path === "/auth/logout")).toBe(true);
    });
  });
});

describe("answer feedback summary", () => {
  it("invites ratings when there are none yet", async () => {
    mockApi({
      "GET /auth/me": () => ({ body: SESSION }),
      "GET /faqs": () => ({ body: FAQS }),
      "GET /feedback/summary": () => ({ body: NO_RATINGS }),
    });
    renderApp("/admin");
    expect(await screen.findByText(/No ratings yet/)).toBeInTheDocument();
  });

  it("shows the helpful rate and the FAQs worth rewriting", async () => {
    mockApi({
      "GET /auth/me": () => ({ body: SESSION }),
      "GET /faqs": () => ({ body: FAQS }),
      "GET /feedback/summary": () => ({
        body: {
          total: 40,
          helpful: 33,
          helpful_rate: 0.825,
          most_unhelpful: [
            { faq_id: 2, question: "What is your return policy?", helpful: 1, unhelpful: 4 },
            { faq_id: 9, question: null, helpful: 0, unhelpful: 2 },
          ],
        },
      }),
    });
    renderApp("/admin");

    const card = within(await screen.findByRole("region", { name: "Answer feedback" }));
    expect(await card.findByText("83%")).toBeInTheDocument();
    expect(card.getByText(/40 ratings/)).toBeInTheDocument();
    expect(card.getByText("What is your return policy?")).toBeInTheDocument();
    expect(card.getByText("Deleted FAQ #9")).toBeInTheDocument();
  });
});
