# 4. Hybrid retrieval as Strategy + Composite, with a confidence threshold

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

Users rarely phrase a question the way the FAQ does.

- **Lexical search (TF-IDF)** is precise when words are shared, but finds nothing for "do you send stuff to canada?" (no shared keyword with "Do you ship internationally?").
- **Semantic search (MiniLM embeddings)** handles paraphrases, but can be fooled by topic-only similarity and gives off-topic questions a non-zero score.

We also need to decide when *not* to answer: a confident wrong answer is worse than "Did you mean…?".

## Decision

- Every retriever implements one `Retriever` protocol (**Strategy**) with the same contract: scores in [0, 1], best first, at most `k` results.
- `HybridRetriever` is a **Composite**: it is itself a `Retriever` that delegates to weighted children and fuses scores as `alpha * semantic + (1 - alpha) * lexical`. Weights must sum to 1, so the fused score keeps the contract.
- A **factory** picks `tfidf`, `embedding` or `hybrid` from `APP_RETRIEVER`. `ChatService` never knows which one it uses.
- Embeddings are stored in a flat **FAISS** inner-product index over L2-normalized vectors (exact cosine).
- `ChatService` applies an `AnswerPolicy`: below `confidence_threshold` it returns a fallback with up to 3 suggestions, hiding suggestions under `suggestion_min_score`.
- Defaults were first set by hand (`alpha = 0.7`, `threshold = 0.4`), then re-tuned with the evaluation script (`python -m app.eval`): FAQs are embedded as question + tags, `alpha = 0.9`, `threshold = 0.45`. The measurements are in the README.

## Consequences

- Adding BM25 or another embedding model means one new class and one factory line.
- Answers are cached behind a `Cache` protocol (memory by default, Redis by configuration). Keys include a fingerprint of the FAQ content, so an edit never serves a stale answer.
- PyTorch is installed from the CPU-only index to keep the image small (~2 GB instead of many GB with CUDA). The model downloads once into a named volume.
