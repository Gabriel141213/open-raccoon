# Open Raccoon v2 — design

Date: 2026-12-17.

## What it is

A board and state store for work that OpenClaw does. Open Raccoon runs no AI.
OpenClaw finds tasks, codes them with any engine and does the final action (a PR, a comment, a report).
Open Raccoon keeps the tasks, asks the user for approval when a source requires it,
and tells OpenClaw when to start and when to finish.

## Flow

1. An OpenClaw scheduled job (the intake) calls `propose_task`. The task enters **Backlog**.
2. If the source asks for approval, the user approves or rejects. Otherwise it goes straight to **Stack**.
3. When a slot is free, Open Raccoon starts a run: status **Working**, a new work token,
   and a webhook to OpenClaw in session `raccoon:<task id>`.
4. OpenClaw reports with `report_progress`, then `submit_result`. Status **Ready**.
5. If the source asks for approval, the user approves the finish or sends the task back with a note
   (back to the top of the Stack). Otherwise it finishes at once.
6. Finishing starts a second run in the same session (status **Finishing**) with the final action.
   OpenClaw does it and calls `report_done` with the link. Status **Done**.

## Statuses and moves

| From | To |
|---|---|
| backlog | stack, rejected, cancelled |
| stack | working, cancelled |
| working | ready, stuck, cancelled |
| ready | finishing, stack (send back), cancelled |
| finishing | done, stuck, cancelled |
| stuck | stack (retry work), finishing (retry finish), cancelled |

Anything else is refused.

## Keeping OpenClaw on the right task

- One OpenClaw session per task: `raccoon:<task id>`, persistent mode. The first message of each run
  carries the task id and the work token.
- A work token per run. Every agent tool except `propose_task` needs task id + token. A new run
  replaces the token, so updates from old runs and other tasks are refused.
- The token also fixes the phase: `submit_result` only in a work run, `report_done` only in a finish run.
- Optional `idempotency_key` on every report: the same key returns the first answer and changes nothing.
- Tasks use optimistic versioning: concurrent changes to the same task cannot both win.
- Duplicate proposals: the same `source` + `source_ref` returns the existing task.

## Stuck

A run becomes **Stuck** when no report arrives for `STUCK_AFTER_MINUTES` (default 20),
when OpenClaw refuses the webhook, or when OpenClaw calls `report_failed`.
Nothing retries on its own. The user retries or cancels.

## Sources

A source is created the first time `propose_task` names it. Per source:
ask before work starts (default yes), ask before the final action (default yes),
final action (open a PR, comment on the source, write a report).
Tasks added on the board use source `Manual`, which defaults to no start approval.
The intake schedule and prompt live in OpenClaw. Sources appear in Settings.

## Interfaces

- MCP (streamable HTTP, `/mcp`, bearer `MCP_TOKEN`): `propose_task`, `get_task`, `report_progress`,
  `submit_result`, `report_done`, `report_failed`.
- OpenClaw webhook: `POST {OPENCLAW_HOOK_URL}` with `message`, `name`, `agentId`, `sessionKey`,
  `sessionMode: persistent`, `idempotencyKey`, `deliver: false`. OpenClaw must allow request session
  keys with the `raccoon:` prefix.
- REST + server-sent events for the web UI, behind a signed session cookie from `ADMIN_TOKEN`.

## Out of scope for this MVP

OAuth for MCP (static token only), editing OpenClaw settings from the UI (env vars),
`waitForCompletion` end-of-run detection, stopping a running OpenClaw session on cancel, multiple users.

## Stack

Python 3.14 with uv, FastAPI, MCP Python SDK, PostgreSQL with SQLAlchemy 2 (async) and Alembic,
httpx, pydantic-settings, structlog, pytest with testcontainers, ruff. Frontend: React + Vite,
plain CSS ported from the mockup.
