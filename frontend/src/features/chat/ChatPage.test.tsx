import { act, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { USER_MESSAGES } from "../../api/errors.ts";
import { answer, fallback, mockFetch, renderApp, setOnline, sseBody } from "../../test/utils.tsx";

const input = () => screen.getByRole("textbox", { name: "Your question" });
const sendButton = () => screen.getByRole("button", { name: "Send message" });
const conversation = () => screen.getByRole("log", { name: "Conversation" });

describe("empty state", () => {
  it("welcomes the user and offers starter questions", () => {
    renderApp();
    expect(screen.getByRole("heading", { name: "Hi! How can we help?" })).toBeInTheDocument();
    const starters = within(screen.getByRole("list", { name: "Popular questions" }));
    expect(starters.getAllByRole("button")).toHaveLength(4);
  });

  it("asks a starter question in one click", async () => {
    const { sent } = mockFetch({ body: answer() });
    const { user } = renderApp();

    await user.click(screen.getByRole("button", { name: "How can I track my order?" }));

    expect(await screen.findByText(/Standard delivery takes/)).toBeInTheDocument();
    expect(sent[0]).toMatchObject({ message: "How can I track my order?" });
    expect(input()).toHaveFocus();
  });
});

describe("sending a message", () => {
  it("sends with Enter and shows the sourced answer with its confidence", async () => {
    const { sent } = mockFetch({ body: answer() });
    const { user } = renderApp();

    await user.type(input(), "how long is delivery{Enter}");

    const log = conversation();
    expect(within(log).getByText("how long is delivery")).toBeInTheDocument();
    expect(await within(log).findByText(/Standard delivery takes/)).toBeInTheDocument();
    expect(within(log).getByText("How long does delivery take?")).toBeInTheDocument();
    expect(within(log).getByText("Shipping")).toBeInTheDocument();
    expect(within(log).getByText("92%")).toBeInTheDocument();
    expect(within(log).getByText(/Strong match/)).toBeInTheDocument();
    expect(input()).toHaveValue("");
    expect(sent).toHaveLength(1);
    expect(sent[0]).toMatchObject({ message: "how long is delivery" });
    expect((sent[0] as { session_id: string }).session_id).toMatch(/^[\w-]{8,64}$/);
  });

  it("inserts a new line with Shift+Enter instead of sending", async () => {
    const { fetchMock } = mockFetch();
    const { user } = renderApp();

    await user.type(input(), "first line{Shift>}{Enter}{/Shift}second line");

    expect(input()).toHaveValue("first line\nsecond line");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("cannot send an empty or blank message", async () => {
    const { fetchMock } = mockFetch();
    const { user } = renderApp();

    expect(sendButton()).toBeDisabled();
    await user.type(input(), "   {Enter}");
    expect(sendButton()).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows a typing indicator while waiting", async () => {
    let release: (value: Response) => void = () => undefined;
    const pending = new Promise<Response>((resolve) => {
      release = resolve;
    });
    vi.stubGlobal("fetch", () => pending);
    const { user } = renderApp();

    await user.type(input(), "hello{Enter}");
    expect(screen.getByText("The assistant is typing")).toBeInTheDocument();
    expect(sendButton()).toBeDisabled();

    await act(async () => {
      release(new Response(sseBody(answer())));
      await pending;
    });
    expect(await screen.findByText(/Standard delivery takes/)).toBeInTheDocument();
    expect(screen.queryByText("The assistant is typing")).not.toBeInTheDocument();
  });

  it("shows a character counter close to the limit", async () => {
    const { user } = renderApp();
    await user.click(input());
    await user.paste("x".repeat(420));
    expect(screen.getByText("420/500")).toBeInTheDocument();
  });
});

describe("suggestions", () => {
  it("offers 'did you mean' chips when unsure, and asks the one clicked", async () => {
    const { sent } = mockFetch(
      { body: fallback(["Do you ship internationally?", "How much does shipping cost?"]) },
      { body: answer() },
    );
    const { user } = renderApp();

    await user.type(input(), "send stuff abroad{Enter}");
    const chips = within(await screen.findByRole("list", { name: "Suggested questions" }));
    await user.click(chips.getByRole("button", { name: "Do you ship internationally?" }));

    await waitFor(() => {
      expect(sent).toHaveLength(2);
    });
    expect(sent[1]).toMatchObject({ message: "Do you ship internationally?" });
  });

  it("lists other matches as related questions", async () => {
    mockFetch({ body: answer() });
    const { user } = renderApp();

    await user.type(input(), "delivery time{Enter}");

    const related = within(await screen.findByRole("list", { name: "Related questions" }));
    expect(
      related.getByRole("button", { name: "How much does shipping cost?" }),
    ).toBeInTheDocument();
  });
});

describe("errors", () => {
  it("shows a friendly error and recovers with Try again", async () => {
    const { sent } = mockFetch({ status: 500, body: { error: {} } }, { body: answer() });
    const { user } = renderApp();

    await user.type(input(), "delivery time{Enter}");
    expect(await screen.findByText(USER_MESSAGES.unexpected)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText(/Standard delivery takes/)).toBeInTheDocument();
    expect(screen.queryByText(USER_MESSAGES.unexpected)).not.toBeInTheDocument();
    expect(sent.map((body) => (body as { message: string }).message)).toEqual([
      "delivery time",
      "delivery time",
    ]);
    // The question is shown once, not duplicated by the retry.
    expect(within(conversation()).getAllByText("delivery time")).toHaveLength(1);
  });

  it("explains rate limiting and briefly holds the retry", async () => {
    mockFetch({ status: 429, body: { error: { code: "rate_limited", message: "x" } } });
    const { user } = renderApp();

    await user.type(input(), "hello{Enter}");

    expect(await screen.findByText(USER_MESSAGES.rate_limited)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeDisabled();
  });

  it("treats a malformed server reply as an error, never renders it", async () => {
    mockFetch({ body: { unexpected: "shape" } });
    const { user } = renderApp();

    await user.type(input(), "hello{Enter}");

    expect(await screen.findByText(USER_MESSAGES.unexpected)).toBeInTheDocument();
  });
});

describe("conversation controls", () => {
  it("starts a new chat, clearing messages and confirming with a toast", async () => {
    mockFetch({ body: answer() });
    const { user } = renderApp();
    const newChat = screen.getByRole("button", { name: "Start a new chat" });
    expect(newChat).toBeDisabled();

    await user.type(input(), "delivery{Enter}");
    await screen.findByText(/Standard delivery takes/);
    await user.click(newChat);

    expect(screen.getByRole("heading", { name: "Hi! How can we help?" })).toBeInTheDocument();
    expect(screen.getByText("Started a new conversation")).toBeInTheDocument();
    expect(input()).toHaveFocus();
  });

  it("copies an answer and confirms it", async () => {
    mockFetch({ body: answer() });
    const { user } = renderApp();

    await user.type(input(), "delivery{Enter}");
    await user.click(await screen.findByRole("button", { name: "Copy answer" }));

    expect(await navigator.clipboard.readText()).toBe(answer().answer);
    expect(screen.getByText("Answer copied")).toBeInTheDocument();
  });

  it("warns when offline and disables sending, then recovers", async () => {
    const { user } = renderApp();
    act(() => {
      setOnline(false);
    });

    expect(screen.getByText(/You're offline/)).toBeInTheDocument();
    await user.type(input(), "hello");
    expect(sendButton()).toBeDisabled();

    act(() => {
      setOnline(true);
    });
    expect(screen.queryByText(/You're offline/)).not.toBeInTheDocument();
    expect(sendButton()).toBeEnabled();
  });
});

describe("AI-written answers (RAG streaming)", () => {
  const ragAnswer = answer({
    answer: "Standard delivery takes 3 to 5 business days, and express takes 1 to 2.",
    mode: "rag",
  });

  it("shows the answer as it is written, then the final reply with its sources", async () => {
    let finish: () => void = () => undefined;
    const encoder = new TextEncoder();
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(
          encoder.encode('event: token\ndata: {"text": "Standard delivery "}\n\n'),
        );
        finish = () => {
          controller.enqueue(encoder.encode(sseBody(ragAnswer, ["takes 3 to 5 days."])));
          controller.close();
        };
      },
    });
    vi.stubGlobal("fetch", () => Promise.resolve(new Response(body)));
    const { user } = renderApp();

    await user.type(input(), "how long is delivery{Enter}");

    // Words appear while the answer is being written; screen readers get one status.
    expect(await screen.findByText(/Standard delivery/)).toBeInTheDocument();
    expect(screen.getByText("The assistant is writing an answer")).toBeInTheDocument();

    await act(async () => {
      finish();
      await Promise.resolve();
    });

    const log = conversation();
    expect(await within(log).findByText(ragAnswer.answer)).toBeInTheDocument();
    expect(within(log).getByText("Written by AI from 2 help-center answers")).toBeInTheDocument();
    const sources = within(within(log).getByRole("list", { name: "Sources" }));
    expect(sources.getAllByRole("listitem")).toHaveLength(2);
    expect(within(log).queryByRole("list", { name: "Related questions" })).not.toBeInTheDocument();
    expect(screen.queryByText("The assistant is writing an answer")).not.toBeInTheDocument();
  });

  it("uses the final reply even if it differs from the streamed words", async () => {
    // e.g. the AI failed half-way and the server fell back to the curated answer.
    mockFetch({ body: sseBody(answer(), ["Half an AI sent"]) });
    const { user } = renderApp();

    await user.type(input(), "delivery{Enter}");

    expect(await screen.findByText(answer().answer)).toBeInTheDocument();
    expect(screen.queryByText(/Half an AI sent/)).not.toBeInTheDocument();
  });

  it("reports a server error sent inside the stream", async () => {
    mockFetch({
      body: 'event: error\ndata: {"error": {"code": "internal_error", "message": "x"}}\n\n',
    });
    const { user } = renderApp();

    await user.type(input(), "hello{Enter}");

    expect(await screen.findByText(USER_MESSAGES.unexpected)).toBeInTheDocument();
  });

  it("treats a stream that ends without a reply as an error", async () => {
    mockFetch({ body: 'event: token\ndata: {"text": "Hi"}\n\n' });
    const { user } = renderApp();

    await user.type(input(), "hello{Enter}");

    expect(await screen.findByText(USER_MESSAGES.unexpected)).toBeInTheDocument();
  });
});

describe("answer feedback", () => {
  it("sends a thumbs up and thanks the user", async () => {
    const reply = answer();
    const { sent } = mockFetch({ body: reply }, { status: 204, body: null });
    const { user } = renderApp();

    await user.type(input(), "delivery{Enter}");
    const helpful = await screen.findByRole("button", { name: "Helpful" });
    expect(screen.getByText("Was this helpful?")).toBeInTheDocument();
    await user.click(helpful);

    expect(helpful).toHaveAttribute("aria-pressed", "true");
    expect(await screen.findByText("Thanks for your feedback")).toBeInTheDocument();
    expect(sent[1]).toEqual({ message_id: reply.message_id, helpful: true });
  });

  it("can be rated on suggestions too, and the vote can be changed", async () => {
    const reply = fallback(["Do you ship internationally?"]);
    const { sent } = mockFetch(
      { body: reply },
      { status: 204, body: null },
      { status: 204, body: null },
    );
    const { user } = renderApp();

    await user.type(input(), "pizza?{Enter}");
    await user.click(await screen.findByRole("button", { name: "Not helpful" }));
    await user.click(screen.getByRole("button", { name: "Helpful" }));

    await waitFor(() => {
      expect(sent).toHaveLength(3);
    });
    expect(sent.slice(1)).toEqual([
      { message_id: reply.message_id, helpful: false },
      { message_id: reply.message_id, helpful: true },
    ]);
    expect(screen.getByRole("button", { name: "Helpful" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Not helpful" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("undoes the vote and explains when the answer can't be rated anymore", async () => {
    mockFetch(
      { body: answer() },
      { status: 404, body: { error: { code: "reply_not_found", message: "x" } } },
    );
    const { user } = renderApp();

    await user.type(input(), "delivery{Enter}");
    const helpful = await screen.findByRole("button", { name: "Helpful" });
    await user.click(helpful);

    expect(await screen.findByText("This answer can no longer be rated.")).toBeInTheDocument();
    expect(helpful).toHaveAttribute("aria-pressed", "false");
  });
});
