# Project Spec: Smart FAQ Assistant (RAG)

---

## 0. Instructions for Claude Code

You are a senior AI/full-stack engineer. Build this project **phase by phase** (Section 10).
- Before coding, show me the folder tree and a short plan, then wait for my "OK".
- After each phase, run the linters and tests, fix any failures, and give me a short summary plus the commands to run the app.
- **Git: do NOT run any git commands** (no `git init`, `add`, `commit`, `branch`, `checkout`, `merge` or `push`, and no `gh`). I manage the repository and push to GitHub myself. At the end of each phase, give me the list of changed files and **suggest** a commit message in Conventional Commits style. Do not add any "Co-Authored-By" line anywhere.
- Create a proper `.gitignore` (Python, Node, `.env`, `*.db`, FAISS index files, model caches) so I can commit safely.
- Do not add features beyond this spec without asking. Never hard-code secrets: use `.env` and provide a `.env.example`.
- **The app must work fully without any paid LLM key** (retrieval-only mode). The LLM is an optional layer on top.

## 0.1 Technology versions (latest stable only)

- Use the **latest stable release** of every tool and library. Never use alpha, beta, RC or canary versions, and never use old majors.
- At the start of Phase 1, **check the current stable version of each dependency** (on npm or PyPI) and show me the list before installing it.
- Baseline as of Dec 2026, which is the minimum:
  - **React 19.3+**
  - **Vite 8+**
  - **TypeScript**, latest stable
  - **Tailwind CSS v4+**
  - **Node.js**, current Active LTS
  - **Python 3.14** (fall back to 3.13 only if a required ML library has no 3.14 wheels; tell me if that happens)
  - FastAPI, Pydantic v2 and SQLModel, all latest stable
- Python packages: use **uv** (`pyproject.toml` + `uv.lock`). Frontend: use **pnpm** with a committed lockfile. Pin exact versions through the lockfiles so builds are reproducible.
- Use only current APIs. Do not use deprecated patterns, for example Pydantic v1 syntax, `@app.on_event` (use lifespan instead), React class components, or `forwardRef` where React 19 does not need it.

## 0.2 Product & UX design (act as a senior product designer)

You are also an **expert product designer**. The UI must look like a real, polished product, not a tutorial demo.
- **Design system first**: before building screens, define design tokens (colours, typography scale, spacing, radius, shadows, motion durations) as Tailwind theme variables. Reuse them everywhere and use no random values.
- **Visual identity**: choose a deliberate, modern look with one accent colour, a good font pairing (for example Inter or Geist for UI and a mono font for code or IDs), generous whitespace, and a clear hierarchy. Avoid a generic "template" look.
- **Every state is designed**: empty, loading (skeletons, not just spinners), success, error (friendly message plus a retry action) and offline/slow.
- **Micro-interactions**: subtle transitions (150–250 ms), hover and focus states, and toasts for feedback. Respect `prefers-reduced-motion`.
- **Light and dark mode** that follows the system setting and can be toggled.
- **Responsive**: mobile-first, tested at 375 px, 768 px and 1280 px.
- **Accessibility (WCAG 2.2 AA)**: semantic HTML, labels, visible focus rings, full keyboard navigation, colour contrast ≥ 4.5:1, `aria-live` for dynamic results.
- **UX writing**: short, clear, human labels and error messages, with no technical jargon shown to users.
- Before the frontend phase, describe the layout of each screen in words (a wireframe), then build it.

## 0.3 Security (OWASP-minded)

- **Secrets** live only in environment variables, with `.env` in `.gitignore` and a `.env.example` containing placeholders. Validate settings at startup and fail fast if a required value is missing.
- **Input validation** on both client and server (Pydantic and Zod), with length limits and an allow-list for enums and language codes.
- **CORS**: an explicit allow-list of origins, never `*` in production.
- **Rate limiting** on public endpoints (for example `slowapi`), returning 429 with a clear message.
- **Security headers** (CSP, X-Content-Type-Options, Referrer-Policy, X-Frame-Options) from a middleware, plus HTTPS in deployment.
- **Errors**: never leak stack traces or internal details to clients. Log them server-side with a request id.
- **Dependencies**: `pip-audit` and `pnpm audit` run in CI, with Dependabot (or Renovate) config included.
- **Docker**: multi-stage builds, slim base images, **non-root user**, no secrets in images, and a healthcheck.
- **Never log** user text in full or any secrets. Log metadata only.

## 0.4 Maintainability & scalability

- **Stateless API** (no in-memory user state that breaks with multiple instances). Configuration comes from the environment (12-factor).
- **Async I/O** for network calls. Run CPU-heavy model inference in a thread pool so the event loop is never blocked.
- **Caching layer behind an interface** (in-memory by default, Redis-ready through config) so it can scale without code changes.
- **API versioning** (`/api/v1`), OpenAPI docs, and consistent error and response shapes.
- **Observability**: structured JSON logs, a request id middleware, a `/health` endpoint (liveness) and a `/ready` endpoint (models loaded).
- **Code organisation by feature**, small modules, and no circular imports. Write docstrings for public classes and functions explaining *why*, not *what*.
- **Pre-commit hooks** (ruff, formatting, type check) and an **ADR folder** (`docs/adr/`) with short notes for key decisions (for example "Why Strategy for providers").
- Do not mention Claude, Claude Code, or AI assistance anywhere in the code, comments, README or commit message suggestions.

## 0.5 Docker-only development (nothing installed on my PC)

My PC has only **Docker Desktop, Git and my code editor**. I do **not** want Python, Node, uv, pnpm or any library installed or upgraded locally.
- **Everything runs in containers**: the dev servers, tests, linters, type checks, package installs and scripts. Never run `pip`, `uv`, `npm`, `pnpm`, `python` or `node` directly on my machine.
- Provide **two compose setups**:
  - `docker-compose.yml` for **development**: source code bind-mounted with **hot reload** (`uvicorn --reload`, Vite dev server with `server.host = true` and file polling if needed on Windows). `node_modules` and `.venv` live in **named volumes**, not on my disk.
  - `docker-compose.prod.yml` for **production**: multi-stage builds, non-root user, no dev tools, and the frontend built and served by Nginx (or Caddy).
- Use **named volumes** for SQLite data and model caches (Hugging Face / Ultralytics weights) so models are downloaded only once.
- Pin base images to the stable version (for example `python:3.14-slim`, `node:<active-LTS>-alpine`). Do not use `latest` tags.
- Add a **`Makefile`** (and a `tasks.ps1` equivalent for Windows PowerShell) with short commands that wrap Docker:
  `make up`, `make down`, `make logs`, `make test`, `make lint`, `make format`, `make shell-backend`, `make add-py pkg=...`, `make add-js pkg=...`.
  Adding a dependency must happen **inside the container** and update the lockfile in the repo.
- Pre-commit checks run in a container too (`make check`), so I don't need pre-commit installed locally.
- Optionally, add a `.devcontainer/devcontainer.json` so VS Code can open the project inside the container.
- In every phase summary, give me **only Docker/make commands** to run, test and stop the app.

## 1. Goal

An intelligent FAQ assistant for a product or topic, for example "a university admissions office" or "an e-commerce store". The user asks a question in natural language and gets the best answer, along with the source FAQ and a confidence score.
**Core requirements** (must never be dropped): a collected FAQ dataset, text preprocessing with **spaCy (or NLTK)**, question matching using **cosine similarity / intent matching**, and the best matching answer shown as a chatbot response in a chat UI.
Our upgrade turns it into a **hybrid semantic search plus RAG** system with a real chat UI, an admin panel and a measured evaluation.

## 2. Features

**Must have (MVP)**
1. **FAQ dataset**: at least 60 Q&A pairs in `data/faqs.json` (`id, question, answer, category, tags`). Generate realistic FAQs for the chosen domain.
2. **Preprocessing pipeline (spaCy)**: lowercase, tokenize, remove stopwords and punctuation, lemmatize, and normalize. This is the required NLP step, so make it visible and tested.
3. **Hybrid retrieval**:
   - Lexical: TF-IDF vectors + **cosine similarity** (scikit-learn) on the preprocessed text
   - Semantic: `sentence-transformers/all-MiniLM-L6-v2` embeddings + cosine similarity (stored in a FAISS or NumPy index)
   - The final score is `α·semantic + (1-α)·lexical`, with α set in config
4. **Confidence threshold**: below the threshold, reply with a polite fallback plus the top 3 "Did you mean…?" suggestions as clickable chips.
5. **Chat UI**: a message list, a typing indicator, suggestion chips, a source FAQ badge with a confidence %, a reset button, and auto-scroll.
6. **Admin panel** (at `/admin`): list, search, create, edit and delete FAQs. Saving **re-indexes automatically**. It is **protected**: an admin login (credentials from env, password hashed with argon2) issues a short-lived JWT in an httpOnly, Secure, SameSite cookie. All `/faqs` write endpoints require the admin role.
7. **Evaluation script**: `python -m app.eval` runs a test set of about 40 *paraphrased* questions and prints **Top-1 / Top-3 accuracy and MRR** for lexical, semantic and hybrid retrieval. Put the results table in the README. Recruiters love measured results.

**Optional layer (if time remains)**
8. **RAG answer generation**: give the top-k FAQs to an LLM (Ollama locally, or Groq/OpenAI with a key) and have it write a natural answer **grounded only in those FAQs**. Show which FAQs it used. Stream the answer token by token (SSE).
9. Conversation memory (the last N turns) for follow-up questions.
10. Thumbs up/down feedback on each answer, stored for analytics.

## 3. Tech stack

| Layer | Choice |
|---|---|
| Frontend | React 19.3+ + TypeScript + Vite 8+, Tailwind CSS v4+, TanStack Query, Zod, React Router (chat and admin) |
| Backend | Python 3.14 (uv), FastAPI, Pydantic v2, pydantic-settings, SQLModel + SQLite (FAQs, feedback) |
| NLP / AI | spaCy (`en_core_web_sm`), scikit-learn (TF-IDF, cosine), sentence-transformers, FAISS (`faiss-cpu`), optional LLM client |
| Quality | ruff, black, mypy, pytest. ESLint, Prettier, Vitest + React Testing Library |
| DevOps | Docker + docker-compose, GitHub Actions CI |

## 4. Architecture and design principles

**Clean / layered architecture**
```
api (routers, schemas) → services (ChatService, FaqAdminService) → domain (entities, interfaces)
                                         ↑
   infrastructure (spaCy preprocessor, TF-IDF & embedding retrievers, FAISS index, LLM clients, SQL repos)
```

**SOLID, applied**
- **S**: `TextPreprocessor`, `Retriever`, `AnswerGenerator` and `FaqRepository` each have a single job. `ChatService` only orchestrates.
- **O**: adding a new retriever (for example BM25) or a new LLM means adding a new class without touching `ChatService`.
- **L**: all retrievers return the same `list[RetrievedFaq]` contract (score between 0 and 1, sorted).
- **I**: keep small Protocols, for example `Retriever.retrieve(query, k)` and `Indexable.rebuild(faqs)`.
- **D**: services receive their abstractions through constructor injection, wired in `api/deps.py`.

**Design patterns (name them in code comments and the README)**
- **Strategy**: `Retriever` → `TfidfRetriever`, `EmbeddingRetriever`, and `HybridRetriever`, which is also a **Composite** that combines child retrievers with weights.
- **Strategy**: `AnswerGenerator` → `ExtractiveAnswerGenerator` (returns the FAQ answer, the default) and `LlmAnswerGenerator` (RAG).
- **Adapter**: `LlmClient` interface with `OllamaClient`, `GroqClient` and `OpenAIClient`.
- **Factory**: build the retriever, generator and LLM client from settings.
- **Pipeline / Chain of Responsibility**: the preprocessing steps are small composable functions or classes (`Lowercase → Tokenize → RemoveStopwords → Lemmatize`).
- **Repository**: `FaqRepository`, `FeedbackRepository`.
- **Observer (simple event)**: `FaqAdminService` emits `faqs_changed`, and the index subscribes to it and rebuilds.
- **Singleton through lifespan**: load the spaCy and embedding models once at startup.

**Domain model (example)**
```python
class Faq(BaseModel): id: int; question: str; answer: str; category: str; tags: list[str]
class RetrievedFaq(BaseModel): faq: Faq; score: float; retriever: str
class ChatResponse(BaseModel):
    answer: str; confidence: float; sources: list[RetrievedFaq]
    suggestions: list[str]; is_fallback: bool; mode: Literal["extractive", "rag"]
```

**Errors.** Use a domain exception hierarchy, a global handler, and the consistent JSON shape `{ "error": { "code", "message" } }`. If the LLM fails, fall back to the extractive answer and never crash the chat.

## 5. Folder structure

```
rag-faq-chatbot/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/              # config, logging, exceptions
│   │   ├── domain/            # models.py, interfaces.py
│   │   ├── services/          # chat_service.py, faq_admin_service.py, events.py
│   │   ├── nlp/               # preprocessing pipeline (spaCy)
│   │   ├── retrieval/         # tfidf.py, embedding.py, hybrid.py, faiss_index.py, factory.py
│   │   ├── generation/        # extractive.py, llm_rag.py, prompts.py, llm_clients/
│   │   ├── persistence/       # db.py, repositories
│   │   ├── api/               # deps.py, v1/chat.py, v1/faqs.py, v1/health.py
│   │   └── eval/              # __main__.py, test_questions.json
│   ├── data/faqs.json
│   ├── tests/                 # unit/ (preprocessor, each retriever, chat service with fakes), integration/
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   └── src/  api/, features/chat/, features/admin/, components/ui/, App.tsx
├── docker-compose.yml          # backend, frontend, (optional) ollama
├── .github/workflows/ci.yml
├── .env.example
└── README.md
```

## 6. API contract (`/api/v1`)

| Method | Path | Description |
|---|---|---|
| POST | `/chat` | `{ message, session_id? }` → `ChatResponse` |
| POST | `/chat/stream` | SSE streaming (RAG mode, optional) |
| POST | `/auth/login` | admin login → sets httpOnly cookie |
| GET/POST | `/faqs` | list (public) / create (admin) |
| PUT/DELETE | `/faqs/{id}` | update / delete (admin, triggers re-index) |
| POST | `/feedback` | `{ message_id, helpful: bool }` (optional) |
| GET | `/health` | liveness + index size + active mode |

## 7. RAG prompt rules (if implemented)

- **Prompt-injection defence**: treat the user message and FAQ text as data. Wrap them in clear delimiters, never let them override the system prompt, cap the input length, and strip markup and control characters.

- The system prompt says: answer **only** from the provided FAQs, say "I don't know" if they are not relevant, keep it short, and never invent policies, prices or dates.
- Keep prompts as templates in `generation/prompts.py`, not inline strings.
- Log the token usage and latency.

## 8. Code quality rules

- Full type hints, with `mypy --strict` on `app/`. TypeScript strict with no `any`.
- No business logic in routers or React components. Use services and custom hooks (`useChat`, `useFaqs`).
- Small functions and no magic numbers. Thresholds, α and k live in `Settings`.
- Use structured logging (request id, latency, top score, mode).
- Frontend: accessible, responsive, with keyboard support (Enter to send, Shift+Enter for a new line).

## 9. Testing

- Unit tests for each preprocessing step, each retriever on a tiny fixture dataset, the hybrid score fusion, the threshold/fallback logic, and the LLM fallback (using a fake client).
- API tests for chat and FAQ CRUD, including re-indexing after edits.
- Frontend tests for sending a message, rendering suggestions and admin form validation.
- Coverage ≥ 80% on `services/`, `retrieval/` and `nlp/`.

## 10. Phases (build in this order)

1. **Scaffold**: tooling, Docker, CI, health endpoint.
2. **Dataset + spaCy preprocessing pipeline**, with tests.
3. **TF-IDF retriever + ChatService (extractive)** + `/chat` endpoint, giving a working baseline.
4. **Embedding retriever + hybrid fusion + threshold/suggestions**.
5. **Evaluation script**, with results recorded in the README.
6. **Chat UI**.
7. **Admin panel + auto re-index (Observer)**.
8. **Optional RAG layer + streaming**.
9. **Polish**: README, demo GIF, deployment.

## 11. Definition of done

- `make up` (Docker only) works and the chatbot answers without any API key.
- CI is green and the evaluation table shows that hybrid retrieval beats lexical-only.
- The README contains: the problem, a demo GIF, a Mermaid architecture diagram, the NLP pipeline explanation, the design patterns and SOLID choices, the eval results, setup steps, the API table, and "How to plug in a new LLM / retriever".
- Deployment: frontend on Vercel, backend on Render or Hugging Face Spaces.
