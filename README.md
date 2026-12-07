# Smart FAQ Assistant

Ask a question in plain language and get the best matching answer from an FAQ, with its source and a confidence score. Hybrid semantic + lexical search, with an optional RAG layer on top. Works fully without any paid LLM key.

> 🚧 Work in progress. The full documentation (architecture, NLP pipeline, evaluation results, design patterns) is added as the project is built.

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
| `embedding` | `all-MiniLM-L6-v2` sentence embeddings in a FAISS index, cosine similarity | Paraphrases |
| `hybrid` (default) | `0.7 × semantic + 0.3 × lexical` | Both |

If the best score is below `APP_CONFIDENCE_THRESHOLD`, the assistant doesn't guess: it replies "Did you mean…?" with up to 3 suggested questions. See [ADR 4](docs/adr/0004-hybrid-retrieval-as-strategy-and-composite.md).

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
