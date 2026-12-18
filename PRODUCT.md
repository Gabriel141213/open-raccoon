# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Python 3.14 + FastAPI server; React + Vite frontend with plain CSS, served by the server from `frontend/dist`. Chosen by the owner (2026-12-17).

## Users

One developer, the owner, on a laptop or desktop. They open the board between other work to approve what OpenClaw proposed, review finished work, and unstick tasks. Phone use is rare. Multi-user is later.

## Product Purpose

Open Raccoon is the board and state store for work that OpenClaw does. OpenClaw finds tasks, codes them with any engine and does the final action (a pull request, a comment, a report). Open Raccoon keeps the tasks and their history, asks the owner for approval where a source needs it, and tells OpenClaw when to start and finish. It runs no AI. Success: a proposed task reaches Done with a link, and nothing runs or spends tokens without the owner seeing it.

## Positioning

A deterministic control layer around OpenClaw: per-task sessions, per-run work tokens that refuse wrong or late updates, optional approvals per source, and stuck tasks that never retry on their own.

## Operating Context

- OpenClaw talks to Open Raccoon only over MCP (`propose_task`, `get_task`, `report_progress`, `submit_result`, `report_done`, `report_failed`).
- Open Raccoon starts runs through OpenClaw's `/hooks/agent` webhook, in session `raccoon:T-<n>`.
- Statuses: Backlog, Stack, Working, Ready, Finishing, Done, Stuck, Rejected, Cancelled.
- The intake (schedule and prompt) lives in OpenClaw. Credentials and coding engines live in OpenClaw.

## Capabilities and Constraints

- Screens: Login (admin token), Board, Task, Settings (sources, OpenClaw link, limits).
- Text from OpenClaw is untrusted and rendered as plain text.
- Live updates via server-sent events.
- Terminology: task, source, backlog, stack, run, work token, session, ready, stuck, final action.

## Brand Commitments

- Name: **Open Raccoon** (owner, 2026-12-16).
- A small flat raccoon logo beside the name (owner, 2026-12-17). No other raccoon theming, mascots or puns.
- Look from the original Esteira mock: dark side menu, white cards, IBM Plex, blue for actions, an orange outline for what waits for the owner, red for stuck.
- Docs are short and direct, without buzzwords (owner, 2026-12-17).

## Evidence on Hand

No real usage data yet. Development tasks come from `scripts/fake_openclaw.py` and are synthetic.

## Product Principles

1. OpenClaw does the work; Open Raccoon decides nothing on its own.
2. Every update must prove which task and run it belongs to.
3. Make what waits for the owner unmistakable.
4. Never spend tokens silently: stuck stays stuck.
5. Treat OpenClaw's text as untrusted.
