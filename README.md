# Smart FAQ Assistant

Ask a question in plain language and get the best matching answer from an FAQ, with its source and a confidence score. Hybrid semantic + lexical search, with an optional RAG layer on top. Works fully without any paid LLM key.

> 🚧 Work in progress. The full documentation (architecture, design patterns, deployment) is added as the project is built.

## Requirements

Only **Docker Desktop** and **Git**. Nothing else is installed on your machine.

## Quick start

```bash
cp .env.example .env
make up          # Windows without make: .\tasks.ps1 up
```

- Frontend: http://localhost:5174
- API docs: http://localhost:8001/docs
- Health: http://localhost:8001/api/v1/health

Host ports are set in `.env` (`BACKEND_PORT`, `FRONTEND_PORT`, `PROD_PORT`) and bound to localhost only.

## Common commands

| make | PowerShell | What it does |
|---|---|---|
| `make up` / `make down` | `.\tasks.ps1 up` / `down` | Start / stop the dev stack (hot reload) |
| `make logs` | `.\tasks.ps1 logs` | Follow logs |
| `make test` | `.\tasks.ps1 test` | Backend + frontend tests |
| `make lint` / `make format` | `.\tasks.ps1 lint` / `format` | Check / fix style |
| `make typecheck` | `.\tasks.ps1 typecheck` | mypy `--strict` + `tsc` |
| `make check` | `.\tasks.ps1 check` | Lint + types + tests (pre-commit gate) |
| `make audit` | `.\tasks.ps1 audit` | Dependency vulnerability scan |
| `make add-py pkg=x` | `.\tasks.ps1 add-py -Pkg x` | Add a backend dependency (updates `uv.lock`) |
| `make add-js pkg=x` | `.\tasks.ps1 add-js -Pkg x` | Add a frontend dependency (updates `pnpm-lock.yaml`) |
| `make nlp text="..."` | `.\tasks.ps1 nlp -Text "..."` | Show what each NLP preprocessing step does to a sentence |
| `make eval` | `.\tasks.ps1 eval` | Measure retrieval quality and the answer policy |
| `make prod-up` | `.\tasks.ps1 prod-up` | Production-like stack on http://localhost:8080 |

## NLP preprocessing pipeline (spaCy)

FAQ questions and user messages go through the same chain of small, independent steps (Pipeline / Chain of Responsibility pattern, in `backend/app/nlp/`):

`clean → lowercase → tokenize → remove_punctuation → remove_stopwords → lemmatize → normalize`

```text
input              | I'm NOT happy: my parcel still hasn't arrived after 10 days!
lowercase          | i'm not happy: my parcel still hasn't arrived after 10 days!
tokenize           | ['i', "'m", 'not', 'happy', ':', 'my', 'parcel', 'still', 'has', "n't", 'arrived', 'after', '10', 'days', '!']
remove_punctuation | ['i', "'m", 'not', 'happy', 'my', 'parcel', 'still', 'has', "n't", 'arrived', 'after', '10', 'days']
remove_stopwords   | ['not', 'happy', 'parcel', "n't", 'arrived', '10', 'days']
lemmatize          | ['not', 'happy', 'parcel', 'not', 'arrive', '10', 'day']
normalize          | ['not', 'happy', 'parcel', 'not', 'arrive', '10', 'day']
```

Negations and question words are kept on purpose (see [ADR 3](docs/adr/0003-keep-negations-and-question-words.md)).

## Retrieval

Three interchangeable strategies (`APP_RETRIEVER`):

| Strategy | How it matches | Good at |
|---|---|---|
| `tfidf` | spaCy-preprocessed words and two-word phrases, cosine similarity | Exact wording |
| `embedding` | `all-MiniLM-L6-v2` embeddings of each question + its tags, in a FAISS index, cosine similarity | Paraphrases |
| `hybrid` (default) | `0.9 × semantic + 0.1 × lexical` | Both |

If the best score is below `APP_CONFIDENCE_THRESHOLD` (0.45), the assistant doesn't guess: it replies "Did you mean…?" with up to 3 suggested questions. See [ADR 4](docs/adr/0004-hybrid-retrieval-as-strategy-and-composite.md).

## Evaluation

`make eval` (`python -m app.eval`) runs **44 paraphrased questions**, written without reusing the FAQ wording and covering all 9 categories, plus **10 off-topic questions**, against the 64 FAQs ([test set](backend/app/eval/test_questions.json)).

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
| Text embedded for each FAQ | question alone / **question + tags** / question + answer | Top-1 77.3% / **84.1%** / 79.5% (semantic). Tags add words users say ("paypal") that questions don't. |
| Hybrid weight α | sweep 0.0 → 1.0 | Accuracy rises with α; **0.9** ties pure semantic and keeps a small lexical share for exact keywords (codes, product names). |
| Confidence threshold | sweep 0.30 → 0.60 | **0.45**, see below. |

### Answer policy at the chosen threshold (0.45)

| Outcome | Share |
|---|---|
| Answered with the right FAQ | 68.2% |
| Not answered, right FAQ offered as a "Did you mean…?" chip | 22.7% |
| **Right answer reached directly or in one click** | **90.9%** |
| Answered with a wrong FAQ | 9.1% |
| Off-topic questions correctly declined | 100% |

A lower threshold (0.30) answers more directly (84.1%) but gives wrong answers 15.9% of the time and answers 20% of off-topic questions. A higher one (0.50) cuts wrong answers to 2.3%, but half of all users would have to click a chip.

**Limits, honestly:** 44 questions written by one person, and the same set was used to choose α and the threshold, so these numbers are optimistic. Lexical matching adds no measurable gain here because the questions are deliberately paraphrased; it helps most when users reuse the FAQ's exact words. A larger, independent test set (e.g. real user logs) is the next step to confirm the tuning.

## Chat UI

React 19 + TypeScript (strict) + Tailwind CSS v4, in `frontend/src/`:

- **Design system first:** every colour, type size, radius, shadow and animation is a token (`styles/tokens.css`, `styles/index.css`). One teal accent, Geist + Geist Mono (self-hosted).
- **Every state designed:** welcome with starter questions, typing indicator ("still looking…" after 5 s), sourced answer with a confidence meter, "Did you mean…?" chips, friendly errors with **Try again**, rate-limit cooldown, offline banner, 404.
- **Accessible (WCAG 2.2 AA):** all text/background pairs measured ≥ 4.5:1 in both themes (lowest 5.4:1), visible focus rings, full keyboard use (Enter sends, Shift+Enter adds a line), conversation announced through an `aria-live` log, confidence written in words (not colour alone), `prefers-reduced-motion` respected.
- **Light / dark** follows the OS and can be toggled; the choice is remembered without a flash on reload.
- **Robust client:** input validated with Zod before sending, server replies validated against the contract (a malformed reply becomes a friendly error, never broken UI), 15 s timeout, a new chat cancels any request in flight.
- Business logic lives in the `useChat` hook; components only render.

## API (`/api/v1`)

| Method | Path | Description |
|---|---|---|
| POST | `/chat` | `{ "message": "...", "session_id"?: "..." }` → answer, confidence, sources, suggestions, `is_fallback`, mode |
| GET | `/health` | Liveness, index size and active answer mode |
| GET | `/ready` | Ready once the dataset, spaCy model and index are loaded |

Errors always use one shape: `{ "error": { "code": "...", "message": "..." } }`. Interactive docs: http://localhost:8001/docs

```bash
curl -X POST http://localhost:8001/api/v1/chat -H "Content-Type: application/json" \
     -d '{"message": "How long does delivery take?"}'
```

## Dataset

`backend/data/faqs.json` holds 64 FAQs for a fictional online store, in 9 categories (orders, shipping, returns, payments, account, products, promotions, privacy, support). It is validated at startup; the API refuses to start if it is invalid.

## Architecture decisions

See [`docs/adr/`](docs/adr/).
