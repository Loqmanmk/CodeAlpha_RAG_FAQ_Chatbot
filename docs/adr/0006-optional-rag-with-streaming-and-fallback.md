# 6. Optional RAG layer: grounded, streamed, never required

- **Status:** Accepted
- **Date:** 2026-12-08

## Context

Curated FAQ answers are always correct, but they can't combine two FAQs or adapt to the exact question. An LLM can write a natural answer, but it costs money or GPU time, it can be slow or down, and it can make things up. The project must work fully without any paid key.

## Decision

- **Off by default** (`APP_LLM_PROVIDER=none`): answers stay extractive. RAG is enabled by configuration only.
- **Adapters** behind one `LlmClient` interface: `OllamaClient` (local, native `/api/chat` JSON lines), and `OpenAIClient` / `GroqClient`, which share an OpenAI-compatible SSE adapter. All use `httpx2` directly, with no vendor SDKs. A factory picks one from settings. There is no default model name: you choose one explicitly, because model names go out of date.
- **Grounding:** the model sees only the top retrieved FAQs, numbered, and must cite them as `[n]`. The cited FAQs become the answer's sources; the markers are removed from the text. If the FAQs don't answer the question, the model must reply with a fixed sentence, which the service turns into "Did you mean…?" suggestions. RAG runs only above the confidence threshold; below it, nothing is sent to the LLM.
- **Prompt-injection defences:** a fixed system prompt (templates in `generation/prompts.py`). User and FAQ text go only into the user message, wrapped in `<question>` / `<faqs>` delimiters. That text has control characters removed, `<` and `>` stripped (so nothing can close a delimiter), and is length-capped. The system prompt tells the model that this text is data.
- **Never break the chat:** any provider failure (timeout, outage, bad key, malformed stream) falls back to the extractive answer, even after some text has streamed. Degraded answers are not cached, so the LLM gets another chance on the next request.
- **Streaming:** `POST /chat/stream` sends server-sent events: `token` events while writing, then one authoritative `done` event with the same shape as `POST /chat`, which replaces the streamed text. Failures after the stream has started arrive as an `error` event. Responses set `X-Accel-Buffering: no`, and Nginx has `proxy_buffering off`.
- **Observability:** token usage, latency and provider are logged for every LLM answer; the prompt and the key never are.

## Consequences

- Swapping or adding a provider is one adapter class and one factory line.
- The UI shows that an answer was written by AI and lists the FAQs it cites. Screen readers get one "writing an answer" status instead of every word, then the full answer.
- Verified live through Nginx with a fake OpenAI-compatible server: tokens arrived about every 0.4 s, not at the end; stopping the server produced the curated answer.
- Not covered: answer quality with a real model is not measured. The evaluation script measures retrieval, not generation. A grounded-answer evaluation (faithfulness and citation accuracy) is the natural next step.
