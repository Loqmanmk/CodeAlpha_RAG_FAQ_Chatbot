# 1. Docker-only development

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

Contributors should be able to run, test and lint the project with only Docker, Git and an editor installed. Local Python or Node toolchains drift between machines and cause "works on my machine" bugs.

## Decision

- Every command (dev servers, tests, linters, type checks, dependency changes) runs in a container, wrapped by `make` targets and an equivalent `tasks.ps1` for Windows.
- Development uses `docker-compose.yml`: source is bind-mounted for hot reload, while the Python venv, `node_modules`, the pnpm store, model caches and SQLite data live in named volumes.
- File watching uses polling, because Docker Desktop on Windows does not forward file-change events into containers.
- Production uses `docker-compose.prod.yml`: multi-stage builds, non-root users, read-only root filesystems, and Nginx serving the built frontend and proxying `/api`.
- Lockfiles (`uv.lock`, `pnpm-lock.yaml`) are committed. Adding a dependency runs inside the container and updates the lockfile in the repo.

## Consequences

- The first `make up` is slow (image builds, dependency install). Later starts reuse volumes and are fast.
- Polling uses a little more CPU than native file events.
- CI installs the toolchain directly on the runner for speed, but uses the same pinned versions and lockfiles.
