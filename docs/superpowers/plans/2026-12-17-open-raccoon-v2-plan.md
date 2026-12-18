# Open Raccoon v2 — implementation plan

Spec: `docs/superpowers/specs/2026-12-17-open-raccoon-v2-design.md`. Layout and rules: `CLAUDE.md`.

1. Project setup: `pyproject.toml` (uv, Python 3.14), `ruff.toml` (C901 8, PLR1702 2),
   `.pre-commit-config.yaml`, `.env.example`, `Dockerfile`, compose service.
2. Domain: task, run, source, events; allowed moves; run/token rules; OpenClaw messages. Unit tests.
3. Application: ports (`ITaskRepository`, `ISourceRepository`, `IOpenClawClient`, `IClock`,
   `ITokenGenerator`, `IEventPublisher`); use cases for propose, review, stack order, dispatch,
   agent reports, finish review, stuck, retry, cancel, sources. Tests with real Postgres + fake OpenClaw.
4. Infra: settings, SQLAlchemy tables + Alembic migration, repositories, httpx OpenClaw client,
   clock, tokens, in-process event publisher.
5. Presentation: FastAPI REST + SSE + cookie auth; MCP tools with bearer auth.
6. Main: composer, background loop (dispatch + stuck check), entry point.
7. Frontend: React screens from the mockup (login, board, task, settings with sources).
8. Dev OpenClaw stand-in that follows the protocol; end-to-end run.
