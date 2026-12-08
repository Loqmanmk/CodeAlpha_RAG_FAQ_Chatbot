# Every target wraps Docker: nothing runs on the host machine.
# Windows users without `make` can use tasks.ps1 with the same task names.

DC      := docker compose
DC_PROD := docker compose -f docker-compose.prod.yml
BE      := $(DC) run --rm --no-deps backend
FE      := $(DC) run --rm --no-deps frontend

.DEFAULT_GOAL := help
.PHONY: help up down logs build ps restart test test-backend test-frontend \
        lint lint-backend lint-frontend format typecheck check audit lock nlp eval admin-credentials \
        llm-up llm-pull \
        shell-backend shell-frontend add-py add-py-dev add-js add-js-dev \
        prod-up prod-down prod-logs

help: ## List available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

# ---- Lifecycle ----
up: ## Start the dev stack (hot reload) in the background
	$(DC) up -d --build

down: ## Stop the dev stack
	$(DC) down

logs: ## Follow logs of all services
	$(DC) logs -f

build: ## Rebuild dev images
	$(DC) build

ps: ## Show running services
	$(DC) ps

restart: down up ## Restart the dev stack

# ---- Quality ----
test: test-backend test-frontend ## Run all tests

test-backend: ## Run backend tests with coverage
	$(BE) uv run --frozen pytest

test-frontend: ## Run frontend tests
	$(FE) sh -c "pnpm install --frozen-lockfile && pnpm test"

lint: lint-backend lint-frontend ## Run all linters (no changes)

lint-backend:
	$(BE) sh -c "uv run --frozen ruff check . && uv run --frozen black --check ."

lint-frontend:
	$(FE) sh -c "pnpm install --frozen-lockfile && pnpm lint && pnpm format:check"

format: ## Auto-format backend and frontend code
	$(BE) sh -c "uv run --frozen ruff check --fix . && uv run --frozen black ."
	$(FE) sh -c "pnpm install --frozen-lockfile && pnpm format"

typecheck: ## Run mypy --strict and tsc
	$(BE) uv run --frozen mypy
	$(FE) sh -c "pnpm install --frozen-lockfile && pnpm typecheck"

check: lint typecheck test ## Pre-commit gate: lint + types + tests

audit: ## Scan dependencies for known vulnerabilities
	$(BE) sh scripts/audit.sh
	$(FE) sh -c "pnpm install --frozen-lockfile && pnpm audit --prod"

# ---- NLP & evaluation ----
nlp: ## Show each preprocessing step: make nlp text="Where is my parcel?"
	$(BE) uv run --frozen python -m app.nlp "$(text)"

eval: ## Measure retrieval quality (Top-1, Top-3, MRR) and the answer policy
	$(BE) uv run --frozen python -m app.eval

# ---- Optional local LLM (RAG) ----
llm-up: ## Start the stack with the local Ollama server
	$(DC) --profile llm up -d --build

llm-pull: ## Download a model into Ollama: make llm-pull model=<name>
	$(DC) --profile llm exec ollama ollama pull $(model)

# ---- Admin ----
admin-credentials: ## Generate admin login settings for .env (asks for a password)
	$(BE) uv run --frozen python -m app.tools.admin_credentials

# ---- Dependencies (lockfiles are updated in the repo) ----
lock: ## Regenerate backend and frontend lockfiles
	$(BE) uv lock
	$(FE) pnpm install

add-py: ## Add a backend dependency: make add-py pkg=name
	$(BE) uv add $(pkg)

add-py-dev: ## Add a backend dev dependency: make add-py-dev pkg=name
	$(BE) uv add --dev $(pkg)

add-js: ## Add a frontend dependency: make add-js pkg=name
	$(FE) pnpm add $(pkg)

add-js-dev: ## Add a frontend dev dependency: make add-js-dev pkg=name
	$(FE) pnpm add -D $(pkg)

# ---- Shells ----
shell-backend: ## Open a shell in the backend container
	$(BE) sh

shell-frontend: ## Open a shell in the frontend container
	$(FE) sh

# ---- Production-like stack ----
prod-up: ## Build and start the production stack on http://localhost:8080
	$(DC_PROD) up -d --build

prod-down: ## Stop the production stack
	$(DC_PROD) down

prod-logs: ## Follow production logs
	$(DC_PROD) logs -f
