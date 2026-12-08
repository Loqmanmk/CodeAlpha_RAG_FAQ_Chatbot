# Smart FAQ Assistant

Ask a question in plain language and get the right answer from a help center, with its source and a confidence score. If the assistant isn't sure, it says so and suggests the closest questions instead of guessing.

**Hybrid semantic + lexical search** (spaCy, TF-IDF, MiniLM embeddings, FAISS), a polished **chat UI**, a protected **admin panel** whose edits reach the assistant instantly, a **measured evaluation**, and an **optional RAG layer** that streams AI-written answers grounded in the FAQs. It works fully without any paid API key.

![Demo: asking questions, sourced answers with confidence, "Did you mean…?" suggestions, dark mode](docs/assets/demo.gif)

## The problem

Help centers hold the answers, but customers don't use the help center's words. "can I send stuff to Canada?" shares no keyword with *"Do you ship internationally?"*, so keyword search fails. And a bot that always answers confidently, even when it shouldn't, is worse than no bot.

This assistant:

- **understands paraphrases:** meaning-based retrieval finds the right FAQ 84% of the time on the first try, versus 36% for keyword matching;
- **knows when it doesn't know:** below a measured confidence threshold it offers "Did you mean…?" chips, and off-topic questions are always declined;
- **stays correct:** answers are curated FAQ text, or AI-written only from those FAQs, with citations and a fallback that never breaks the chat;
- **stays current:** admins edit FAQs, and the next question already uses the change;
- **follows the conversation:** "how long is it valid?" after a gift-card question finds the gift-card answer;
- **learns what fails:** 👍/👎 on every answer shows admins which FAQs to rewrite.

## Highlights

| | |
|---|---|
| **NLP** | A visible spaCy pipeline (clean → lowercase → tokenize → remove punctuation → remove stopwords → lemmatize → normalize) feeding TF-IDF with cosine similarity |
| **Retrieval** | Hybrid `0.9 × semantic + 0.1 × lexical` (MiniLM + FAISS, TF-IDF), tuned by evaluation |
| **Evaluation** | Top-1 / Top-3 / MRR on 44 paraphrased questions, plus an answer-policy sweep |
| **Chat UI** | React 19, design tokens, an animated mascot (Boxy) whose mood follows the answer, every state designed, WCAG 2.2 AA (contrast measured), light/dark |
| **Admin** | argon2 + JWT in an httpOnly cookie; create/edit/delete re-indexes automatically (Observer pattern) |
| **RAG (optional)** | Ollama / Groq / OpenAI adapters, prompt-injection defences, citations, SSE streaming, extractive fallback |
| **Memory & feedback** | Follow-up questions use the last turns (stateless: kept in the cache); 👍/👎 per answer with an admin summary, no user text stored |
| **Engineering** | Clean architecture, SOLID, named design patterns, `mypy --strict`, 396 backend tests (100% coverage), 82 frontend tests, Docker-only workflow, CI, 7 ADRs |

## Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend · React 19 + TypeScript"]
        Chat["Chat page<br/>useChat (SSE)"]
        Admin["Admin panel<br/>useFaqs · useSession"]
    end

    subgraph API["API layer · FastAPI /api/v1"]
        R1["/chat · /chat/stream"]
        R2["/faqs · /auth"]
    end

    subgraph Services["Services"]
        CS["ChatService<br/>cache → retrieve → policy → generate"]
        FS["FaqAdminService"]
        AS["AuthService"]
        BUS(("EventBus<br/>FaqsChanged"))
        IU["IndexUpdater"]
    end

    subgraph Domain["Domain · entities + Protocols"]
        P["Retriever · AnswerGenerator · Cache<br/>FaqRepository · TextPreprocessor · LlmClient"]
    end

    subgraph Infra["Infrastructure"]
        NLP["spaCy pipeline"]
        HYB["HybridRetriever"]
        TF["TfidfRetriever"]
        EMB["EmbeddingRetriever<br/>MiniLM + FAISS"]
        GEN["Extractive / LLM RAG generator"]
        LLM["Ollama · Groq · OpenAI adapters"]
        DB[("SQLite<br/>SqlFaqRepository")]
        C[("Memory / Redis cache")]
    end

    Chat --> R1 --> CS
    Admin --> R2 --> FS & AS
    CS --> HYB --> TF & EMB
    TF --> NLP
    CS --> GEN --> LLM
    CS --> C
    FS --> DB
    FS -- publishes --> BUS -- notifies --> IU -- rebuilds --> HYB
    Services -.depend on.-> Domain
    Infra -.implement.-> Domain
```

Dependencies point inwards: routers call services, services depend only on domain **Protocols**, and infrastructure implements them. Concrete classes are chosen in one place, the composition root (`app/container.py`).

### What happens when you ask a question

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatService
    participant K as Cache
    participant R as HybridRetriever
    participant G as AnswerGenerator
    U->>C: "can I send stuff to Canada?"
    C->>K: key = index fingerprint + policy + question
    alt cached
        K-->>C: reply
    else not cached
        C->>R: retrieve (worker thread)
        R-->>C: FAQs scored 0–1, best first
        alt best score ≥ 0.45
            C->>G: generate from top FAQs
            G-->>U: tokens (RAG mode, SSE)
            G-->>C: final answer + cited FAQs
        else below the threshold
            C-->>C: "Did you mean…?" suggestions
        end
        C->>K: store (unless degraded)
    end
    C-->>U: done: answer, sources, confidence
```

## How it works

### 1. NLP preprocessing (spaCy)

FAQ questions and user messages go through the same chain of small, independent steps (Pipeline / Chain of Responsibility, in `backend/app/nlp/`). Try it with `make nlp text="..."`:

```text
input              | I'm NOT happy: my parcel still hasn't arrived after 10 days!
lowercase          | i'm not happy: my parcel still hasn't arrived after 10 days!
tokenize           | ['i', "'m", 'not', 'happy', ':', 'my', 'parcel', 'still', 'has', "n't", 'arrived', 'after', '10', 'days', '!']
remove_punctuation | ['i', "'m", 'not', 'happy', 'my', 'parcel', 'still', 'has', "n't", 'arrived', 'after', '10', 'days']
remove_stopwords   | ['not', 'happy', 'parcel', "n't", 'arrived', '10', 'days']
lemmatize          | ['not', 'happy', 'parcel', 'not', 'arrive', '10', 'day']
normalize          | ['not', 'happy', 'parcel', 'not', 'arrive', '10', 'day']
```

Negations and question words are kept on purpose: "not arrived" and "arrived" are different questions ([ADR 3](docs/adr/0003-keep-negations-and-question-words.md)).

### 2. Retrieval

| Strategy (`APP_RETRIEVER`) | How it matches | Good at |
|---|---|---|
| `tfidf` | Preprocessed words and two-word phrases, cosine similarity | Exact wording |
| `embedding` | `all-MiniLM-L6-v2` vectors of each question + its tags, exact cosine search in FAISS | Paraphrases |
| `hybrid` (default) | `0.9 × semantic + 0.1 × lexical` | Both |

### 3. Answer policy

Below a confidence of **0.45** the assistant doesn't answer. It offers up to 3 "Did you mean…?" questions, and hides weak ones (< 0.2), so a question about pizza gets a plain "I couldn't find that". The thresholds come from the evaluation below.

### 4. Optional AI-written answers (RAG)

Off by default. When it's on, an LLM writes one answer **only from the top FAQs**, cites them as `[n]` (shown as sources), and may decline (shown as suggestions). User and FAQ text are cleaned, length-capped and wrapped in delimiters as data, never as instructions (prompt-injection defence). **Any LLM failure falls back to the curated answer.** Answers stream word by word over server-sent events ([ADR 6](docs/adr/0006-optional-rag-with-streaming-and-fallback.md)).

| Provider | `.env` |
|---|---|
| Local, free (Ollama) | `APP_LLM_PROVIDER=ollama`, `APP_LLM_MODEL=<model>`, then `make llm-up` and `make llm-pull model=<model>` |
| Groq | `APP_LLM_PROVIDER=groq`, `APP_LLM_MODEL=<model>`, `APP_LLM_API_KEY=<key>` |
| OpenAI | `APP_LLM_PROVIDER=openai`, `APP_LLM_MODEL=<model>`, `APP_LLM_API_KEY=<key>` |

### 5. Conversation memory and feedback

Each chat session remembers its last 3 turns, stored in the cache (memory or Redis) and never in the API process. A short message that refers back ("how long is it **valid**?", "and for express?") is also searched together with the previous question, and that context is used **only if it makes the match clearly more confident**, so changing topic isn't dragged back. Every reply can be rated 👍/👎. Admins see the helpful rate and which FAQs most often didn't help. No user text is stored ([ADR 7](docs/adr/0007-conversation-memory-and-answer-feedback.md)).

## Evaluation

`make eval` runs **44 paraphrased questions**, written without reusing the FAQ wording and covering all 9 categories, plus **10 off-topic questions**, against the 64 FAQs ([test set](backend/app/eval/test_questions.json)).

### Retrieval quality

| Retriever | Top-1 | Top-3 | MRR |
|---|---|---|---|
| Lexical (TF-IDF) | 36.4% | 45.5% | 0.438 |
| Semantic (MiniLM) | 84.1% | 100.0% | 0.920 |
| **Hybrid (α = 0.9, default)** | **84.1%** | **100.0%** | **0.920** |

Hybrid retrieval is **2.3× more accurate than lexical-only** at Top-1, and the right FAQ is always in its top 3.

### What the evaluation changed

| Decision | Measured | Result |
|---|---|---|
| Text embedded for each FAQ | question alone / **question + tags** / question + answer | Top-1 77.3% / **84.1%** / 79.5%. Tags add words users say ("paypal") that questions don't. |
| Hybrid weight α | sweep 0.0 → 1.0 | Accuracy rises with α; **0.9** ties pure semantic and keeps a small lexical share for exact keywords. |
| Confidence threshold | sweep 0.30 → 0.60 | **0.45**, see below. |

### Answer policy at the chosen threshold (0.45)

| Outcome | Share |
|---|---|
| Answered with the right FAQ | 68.2% |
| Not answered, right FAQ offered as a "Did you mean…?" chip | 22.7% |
| **Right answer reached directly or in one click** | **90.9%** |
| Answered with a wrong FAQ | 9.1% |
| Off-topic questions correctly declined | 100% |

A lower threshold (0.30) answers more directly (84.1%) but is wrong 15.9% of the time and answers 20% of off-topic questions. A higher one (0.50) cuts wrong answers to 2.3%, but half of all users would have to click a chip.

### Conversation memory

Top-1 on the second message of 18 two-turn conversations ([cases](backend/app/eval/follow_ups.json)):

| Conversation | Cases | Without memory | With memory |
|---|---|---|---|
| Follow-ups (need the context) | 12 | 33.3% | **83.3%** |
| Topic switches (must ignore it) | 6 | 100.0% | **100.0%** |

**Limits, honestly:** the questions were written by one person, and the same sets were used to choose α, the threshold and the memory margin, so these numbers are optimistic. Lexical matching adds no measurable gain on deliberately reworded questions; it helps when users reuse the FAQ's exact words. A larger, independent test set (e.g. real user questions) is the next step.

## Design patterns and SOLID

| Pattern | Where | Why |
|---|---|---|
| **Strategy** | `Retriever` → `TfidfRetriever`, `EmbeddingRetriever`, `HybridRetriever`; `AnswerGenerator` → `ExtractiveAnswerGenerator`, `LlmAnswerGenerator` | Swap how we search or answer without touching `ChatService` |
| **Composite** | `HybridRetriever` (weighted children) | Looks like one retriever; blending is configuration |
| **Adapter** | `LlmClient` → `OllamaClient`, `GroqClient`, `OpenAIClient`; `RedisCache`; `SentenceTransformerEncoder` | Each provider's wire format stays behind one interface |
| **Factory** | `retrieval/factory.py`, `generation/factory.py`, `caching/factory.py` | Concrete classes chosen from settings, in one place |
| **Pipeline / Chain of Responsibility** | `nlp/steps.py` | Small preprocessing steps, each testable and reorderable |
| **Repository** | `FaqRepository` → `SqlFaqRepository` | Services never see SQL; PostgreSQL means one new class |
| **Observer** | `FaqAdminService` → `EventBus[FaqsChanged]` → `IndexUpdater` | Edits re-index without the admin service knowing about indexes |
| **Singleton through lifespan** | `app/main.py`, `app/container.py` | Models load once at startup and are shared |

- **S:** each class has one job. `ChatService` only orchestrates (cache → retrieve → policy → generate).
- **O:** new retrievers, LLMs and caches are new classes plus one factory line.
- **L:** every retriever honours one contract (scores in [0, 1], best first, at most `k`), enforced by shared ranking code and tests.
- **I:** small Protocols (`Retriever`, `Indexable`, `Cache`, `TextEncoder`…), combined only where needed (`IndexedRetriever`).
- **D:** services receive abstractions through their constructors, wired in `container.py`; tests inject fakes.

## Security

- **Secrets** only in environment variables. `.env` is git-ignored, and settings are validated at startup (fail fast; admin settings are required in production).
- **Admin:** an argon2id password hash in `.env` (never the password), a 30-minute JWT in an **httpOnly, Secure, SameSite=Strict** cookie, the JWT algorithm pinned, sign-in limited to 5 attempts per minute per IP, and the password check always runs so timing can't reveal usernames.
- **Input validation** on both sides (Pydantic and Zod), with length limits and allow-lists for categories, providers and models.
- **Headers:** CSP, X-Frame-Options, nosniff, Referrer-Policy and HSTS in production, from both the API middleware and Nginx/Vercel. CORS uses an explicit allow-list (`*` is refused in production).
- **Errors** always use one shape, `{ "error": { "code", "message" } }`. No stack traces reach clients; logs carry a request id. User text and secrets are never logged.
- **Supply chain:** strict `pip-audit` (nothing silently skipped) and `pnpm audit` in CI, Dependabot, pinned lockfiles and images.
- **Containers:** multi-stage builds, non-root users, a read-only root filesystem in production, health checks, and no internal hostnames leaked through redirects.

## Quick start

Requirements: **Docker Desktop** and **Git** only. Nothing else is installed on your machine.

```bash
cp .env.example .env
make up                     # Windows without make: .\tasks.ps1 up
```

- Chat: http://localhost:5174
- Admin: http://localhost:5174/admin (run `make admin-credentials` first, see below)
- API docs: http://localhost:8001/docs

The first start downloads the embedding model into a Docker volume (about 90 MB, once).

### Common commands

| make | PowerShell | What it does |
|---|---|---|
| `make up` / `make down` | `.\tasks.ps1 up` / `down` | Start / stop the dev stack (hot reload) |
| `make logs` | `.\tasks.ps1 logs` | Follow logs |
| `make check` | `.\tasks.ps1 check` | Lint, types and all tests (the pre-commit gate) |
| `make test` | `.\tasks.ps1 test` | Backend and frontend tests |
| `make lint` / `make format` | `.\tasks.ps1 lint` / `format` | Check / fix style |
| `make audit` | `.\tasks.ps1 audit` | Dependency vulnerability scan |
| `make eval` | `.\tasks.ps1 eval` | Retrieval and answer-policy evaluation |
| `make nlp text="..."` | `.\tasks.ps1 nlp -Text "..."` | Show each NLP preprocessing step |
| `make admin-credentials` | `.\tasks.ps1 admin-credentials` | Generate the admin settings for `.env` |
| `make llm-up` / `make llm-pull model=x` | `.\tasks.ps1 llm-up` / `llm-pull -Pkg x` | Start the local LLM / download a model |
| `make add-py pkg=x` / `make add-js pkg=x` | `.\tasks.ps1 add-py -Pkg x` / `add-js -Pkg x` | Add a dependency (updates the lockfile) |
| `make prod-up` | `.\tasks.ps1 prod-up` | Production-like stack on http://localhost:8080 |

Host ports are set in `.env` (`BACKEND_PORT`, `FRONTEND_PORT`, `PROD_PORT`) and bound to localhost only. Every other setting is documented in [`.env.example`](.env.example).

### Admin panel

```bash
make admin-credentials      # asks for a password, prints 3 lines: paste them into .env
make up
```

Then sign in at `/admin` to search, create, edit and delete FAQs. **Each change re-indexes the assistant before the save returns** ([ADR 5](docs/adr/0005-admin-auth-and-reindex-on-change.md)). Without these settings, the chat works and the admin panel stays disabled.

## API (`/api/v1`)

| Method | Path | Description |
|---|---|---|
| POST | `/chat` | `{ "message": "...", "session_id"?: "..." }` → answer, confidence, sources, suggestions, `is_fallback`, mode, `message_id`. With a `session_id`, follow-ups use the last turns |
| POST | `/chat/stream` | Same request as server-sent events: `token` pieces (RAG), then a final `done` with the full reply |
| POST | `/auth/login` | `{ username, password }` → sets the admin session cookie (204) |
| POST | `/auth/logout` | Clears the session cookie |
| GET | `/auth/me` | The signed-in admin, or 401 |
| GET | `/faqs?q=&category=` | List and search FAQs (public) |
| GET | `/faqs/{id}` | One FAQ (public) |
| POST | `/faqs` | Create (admin) → re-index |
| PUT / DELETE | `/faqs/{id}` | Update / delete (admin) → re-index |
| POST | `/feedback` | `{ message_id, helpful }` → rate a reply (204); voting again changes the vote |
| GET | `/feedback/summary` | Helpful rate and the FAQs most often rated unhelpful (admin) |
| GET | `/health` | Liveness, index size and active answer mode |
| GET | `/ready` | Ready once the database, models and index are loaded |

```bash
curl -X POST http://localhost:8001/api/v1/chat -H "Content-Type: application/json" \
     -d '{"message": "can I send stuff to Canada?"}'
```

## How to plug in a new retriever or LLM

### A new retriever (e.g. BM25)

1. Implement the `IndexedRetriever` protocol (`app/domain/interfaces.py`). Reuse `top_k` so you get the shared contract (scores in [0, 1], best first, ties by id) for free:

    ```python
    # app/retrieval/bm25.py
    class Bm25Retriever:
        name = "bm25"

        def __init__(self, preprocessor: TextPreprocessor) -> None: ...
        @property
        def size(self) -> int: ...
        @property
        def version(self) -> str: ...                 # faq_fingerprint(faqs)
        def rebuild(self, faqs: Sequence[Faq]) -> None: ...
        def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
            scores = ...                              # normalized to [0, 1]
            return top_k(scores, self._faqs, k, self.name)
    ```

2. Add `"bm25"` to `RetrieverKind` in `app/core/config.py` and one `case` in `app/retrieval/factory.py`. It can also be a child of `HybridRetriever` with its own weight.
3. Run `make eval` to compare it with the others. `ChatService`, the API and the UI don't change.

### A new LLM provider

- **OpenAI-compatible API:** subclass the existing adapter and set two attributes:

    ```python
    # app/generation/llm_clients/openai_compatible.py
    class MyProviderClient(OpenAICompatibleClient):
        provider_name = "myprovider"
        default_base_url = "https://api.myprovider.example/v1"
    ```

- **Any other API:** implement `LlmClient` (`app/generation/llm_clients/base.py`). `stream_chat()` yields `LlmChunk(text=...)` and raises `LlmError` on failure; the RAG generator handles the fallback.

Then add the name to `LlmProvider` (and `KEYED_PROVIDERS` if it needs a key) in `config.py`, and one `case` in `app/generation/factory.py`. Test it offline with `httpx2.MockTransport`, like `tests/unit/generation/test_llm_clients.py`.

## Quality

- **Backend:** ruff, black, `mypy --strict`, pytest. **396 tests, 100% coverage**: unit tests with fakes, integration tests over HTTP, and end-to-end re-index, memory and feedback tests.
- **Frontend:** ESLint (strict type-aware and accessibility rules), Prettier, `tsc` strict, Vitest + Testing Library. **82 tests**, written as user journeys.
- **CI** (GitHub Actions): lint, types, tests and audits for both apps, plus production image builds.
- **Verified in a real browser** at 375 / 768 / 1280 px in both themes, and under the production CSP.

## Deployment

The frontend goes to **Vercel** and the backend to **Hugging Face Spaces** (Docker, free CPU), with Vercel forwarding `/api` so the browser sees a single origin. Render is a paid alternative (`render.yaml`). Step-by-step guide: **[docs/deployment.md](docs/deployment.md)**.

## Project structure

```
backend/
  app/
    api/            routers, schemas, dependencies
    services/       ChatService, FaqAdminService, AuthService, events, index updater
    domain/         entities and Protocols (no framework code)
    nlp/            spaCy preprocessing pipeline
    retrieval/      TF-IDF, embeddings + FAISS, hybrid, ranking, factory
    generation/     extractive, LLM RAG, prompts, provider adapters
    persistence/    SQLite engine, FAQ repository, JSON seed
    caching/        memory and Redis caches
    eval/           evaluation script and labelled questions
    core/           config, logging, errors, middleware, security, rate limits
    container.py    composition root
  data/faqs.json    64 FAQs (seed)
  tests/            unit/ and integration/
frontend/src/
  api/              fetch client, SSE parser, Zod schemas, errors
  features/chat/    chat page, useChat, components
  features/admin/   admin pages, hooks, form validation
  components/ui/    design-system primitives
  styles/           design tokens
docs/               ADRs, deployment guide, demo
```

## Limitations and next steps

- **Evaluation size:** 44 hand-written questions. Real user questions would give a stronger, independent test set.
- **RAG quality isn't measured:** the evaluation covers retrieval, not generated answers. A faithfulness and citation check is the next step.
- **Single instance:** an FAQ edit rebuilds the index only on the instance that received it. To scale out, broadcast `FaqsChanged` over Redis pub/sub and move to PostgreSQL.
- **Follow-up detection is a heuristic** (English, short messages that refer back). An LLM query rewriter could do better when RAG is on.
- **Feedback stores no question text** (privacy by default), so it shows which answers fail but not what people asked.

## Architecture decisions

| ADR | Decision |
|---|---|
| [1](docs/adr/0001-docker-only-development.md) | Docker-only development |
| [2](docs/adr/0002-typescript-6-and-eslint-9.md) | TypeScript 6 and ESLint 9 (plugin compatibility) |
| [3](docs/adr/0003-keep-negations-and-question-words.md) | Keep negations and question words in preprocessing |
| [4](docs/adr/0004-hybrid-retrieval-as-strategy-and-composite.md) | Hybrid retrieval as Strategy + Composite, with a confidence threshold |
| [5](docs/adr/0005-admin-auth-and-reindex-on-change.md) | Admin authentication and re-indexing on change |
| [6](docs/adr/0006-optional-rag-with-streaming-and-fallback.md) | Optional RAG: grounded, streamed, never required |
| [7](docs/adr/0007-conversation-memory-and-answer-feedback.md) | Conversation memory and answer feedback |
