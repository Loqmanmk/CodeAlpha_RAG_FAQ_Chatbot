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
| `make prod-up` | `.\tasks.ps1 prod-up` | Production-like stack on http://localhost:8080 |

## Architecture decisions

See [`docs/adr/`](docs/adr/).
