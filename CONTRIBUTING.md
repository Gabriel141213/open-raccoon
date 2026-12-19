# Contributing

Open an issue before a large change, so we can agree on it first. Small fixes can go straight to a pull request.
Report security problems as described in [SECURITY.md](SECURITY.md), not in an issue.

## Setup

You need Docker, and Node.js 22 for the frontend. Python runs in the dev image:

```bash
docker build --target dev -t open-raccoon-v2:dev .
cd frontend && npm ci
```

To run the app itself, follow the [README](README.md#set-it-up).

## Before you open a pull request

```bash
./scripts/dev.sh python -m pytest            # starts a throwaway PostgreSQL
./scripts/dev.sh ruff check .
./scripts/dev.sh ruff format .
cd frontend && npm run build
```

With [pre-commit](https://pre-commit.com) installed, `pre-commit install` runs ruff on every commit.

## Rules

- Read [CLAUDE.md](CLAUDE.md) for the code structure, code principles and test rules. They apply to people too.
- Branch from `main`: `feat/`, `fix/`, `refactor/` or `docs/`.
- Use [Conventional Commits](https://www.conventionalcommits.org) for commits and the pull request title.
- A bug fix needs a test that reproduces the bug.
- Update the docs when behavior changes.
- Never commit secrets. Add new variables to `.env.example` without values.

Pull requests are squash-merged once CI passes and all conversations are resolved.

By taking part you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).
Contributions are released under the [MIT license](LICENSE).
