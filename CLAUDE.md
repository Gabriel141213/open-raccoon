# CLAUDE.md

## Project

Open Raccoon: a board and state store for work that OpenClaw does. Python `>=3.14`, managed with `uv`.
Read the README and `docs/superpowers/specs/` before changing behavior.

## Directory structure

```
src/open_raccoon/
  domain/            business rules and schemas; imports nothing from outside
    models/          Pydantic models
    services/        pure business-rule functions
    exceptions.py
  application/       use cases and ports
    interfaces/      ports (ABC), one per file, prefixed with I (ITaskRepository)
    use_cases/       orchestration; depends only on interfaces
    exceptions.py
  infra/             concrete adapters (APIs, database, config)
    api/<system>/    one subpackage per external system
    persistence/     repositories, tables and migrations
    config/          settings (pydantic-settings)
    exceptions.py    InfraError and subclasses
  presentation/      HTTP API, MCP tools and the web frontend mount
  main/
    composer/        the ONLY place that instantiates concrete adapters
    execute.py       entry point
  observability/     neutral logging (structlog), importable from any layer
  __main__.py
tests/               one test_<module>.py file per module
  conftest.py        isolates the developer's .env
frontend/            React + Vite web app
docs/superpowers/    development specs and plans
scripts/             development helpers
```

Dependency rule: always inward. `domain` <- `application` <- `infra`/`presentation` <- `main`.
Swapping a database, external system or transport must only require editing the adapter and the composer.

## Code principles

- **No deep nesting.** Maximum 2 levels of `if`/`for`. Use guard clauses and early returns.
  Extract loop bodies into named functions. Prefer comprehensions or `map` over nested loops.
- **Decoupling.** Depend on interfaces, inject dependencies through the constructor. Never instantiate an adapter inside a use case.
- **Small, single-purpose functions.** The name says what the function does. No boolean flags that change behavior; write two functions instead.
- **Maintainability over cleverness.** Obvious code, full names, no invented abbreviations.
- Comments explain the *why* and non-obvious decisions, never the *what*.
- Layer-specific exceptions. Messages never interpolate credentials.
- Logs: static event string, context in kwargs.

## Tests

Tests verify **observable behavior**, not implementation.

- Test the public contract: input -> output/effect. Names describe the behavior
  (`test_a_late_update_from_an_old_run_is_refused`).
- Do not mock what can run for real. Database: testcontainers. Domain rules: realistic sample data.
- Fakes (in-memory implementations of ports) are acceptable at external-system boundaries; mocks that only check "was called" are not.
- Forbidden: tests that only restate the implementation, tests without a meaningful assert, tests tweaked just to pass.
- Every fixed bug gets a test that reproduces it before the fix.
- Mark tests that need Docker with `@pytest.mark.postgres`.

## Commands

Python runs in the dev image (`docker build --target dev -t open-raccoon-v2:dev .`) through `scripts/dev.sh`:

```bash
./scripts/dev.sh python -m pytest                    # full suite (starts a throwaway PostgreSQL)
./scripts/dev.sh python -m pytest -m "not postgres"  # unit tests only
./scripts/dev.sh ruff check --fix . && ./scripts/dev.sh ruff format .
cd frontend && npm run build
```

## Pre-commit (mandatory)

`ruff` (lint + format) runs in pre-commit via `.pre-commit-config.yaml`, with rules in `ruff.toml`.
`C901` (complexity 8) and `PLR1702` (max 2 nested blocks) make the nesting rule enforceable.
Never use `--no-verify`. Fix the root cause instead of adding `# noqa`; when `noqa` is unavoidable, justify it in the comment.

## Git and PRs

- Branch from `main`: `feat/`, `fix/`, `refactor/`, `docs/`.
- Conventional Commits.
- Pre-PR checklist: clean pre-commit, passing tests, docs updated if behavior changed.

## Security

Never commit `.env`, `secrets.json`, certificates or tokens. New variables go into `.env.example` without values.
