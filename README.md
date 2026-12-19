# Open Raccoon

A board for work that [OpenClaw](https://docs.openclaw.ai) does. OpenClaw finds tasks, codes them with any
engine and does the final action (a pull request, a comment, a report). Open Raccoon keeps the tasks and
their history, asks you for approval where a source needs it, and tells OpenClaw when to start and finish.
Open Raccoon runs no AI.

Design: [spec](docs/superpowers/specs/2026-12-17-open-raccoon-v2-design.md) ·
[plan](docs/superpowers/plans/2026-12-17-open-raccoon-v2-plan.md)

Requirements: Docker; `docker compose up -d postgres` starts a local PostgreSQL on port 55432.

## How a task moves

```
OpenClaw intake job ─► propose_task ─► Backlog ─(you approve, optional)─► Stack
Stack ─(free slot)─► Working: webhook to OpenClaw, session raccoon:T-12, new work token
OpenClaw ─► report_progress … submit_result ─► Ready ─(you approve, optional)─► Finishing
OpenClaw does the final action ─► report_done ─► Done
No report for 20 minutes, refused webhook or report_failed ─► Stuck (never retried; you retry or cancel)
```

Every report must carry the task id and the work token of the current run. A new run replaces the token,
so reports for another task or from an old run are refused and logged on the task.

## Set it up

Tested on Linux (arm64) with Docker, OpenClaw 2026.12.14 and Claude Code as OpenClaw's AI.
Both services listen on 127.0.0.1 only; reach them through an SSH tunnel.
Free disk needed: about 4 GB (OpenClaw image ~3 GB, Claude Code ~300 MB).

### 1. Open Raccoon

```bash
docker compose up -d postgres
cp .env.example .env          # fill ADMIN_TOKEN, MCP_TOKEN, OPENCLAW_HOOK_TOKEN (openssl rand -hex 24)
cd frontend && npm ci && npm run build && cd ..
docker build --target app -t open-raccoon-v2:app .
docker run -d --name raccoon-v2 --restart unless-stopped --network host --env-file .env open-raccoon-v2:app
```

Open `PUBLIC_URL` and sign in with `ADMIN_TOKEN`.

### 2. OpenClaw configuration

The files in `deploy/openclaw/` are the working configuration. Copy and fill them:

```bash
cp deploy/openclaw/openclaw.env.example deploy/openclaw/openclaw.env   # fill every value; never commit it
sed 's#OWNER/REPO#your-user/your-repo#g' deploy/openclaw/intake-prompt.txt > deploy/openclaw/intake-prompt.local.txt
```

`openclaw.json5` already contains what the Gateway needs and the docs do not spell out:
`gateway.mode: "local"`, `bind: "loopback"`, hooks limited to the `raccoon:` session prefix
(`hook:` must also be listed or the Gateway refuses to start), Open Raccoon as an MCP server,
and Claude Code (`claude-cli`) as the model runtime. Its `${...}` values come from `openclaw.env`.

### 3. OpenClaw container, Claude Code and git

```bash
IMAGE=ghcr.io/openclaw/openclaw:2026.12.14
docker pull $IMAGE
docker volume create raccoon-openclaw-home
# Config, agent instructions and git settings go into the persistent home volume.
docker run --rm --network none -v raccoon-openclaw-home:/home/node -v "$PWD/deploy/openclaw":/seed:ro \
  --entrypoint sh $IMAGE -c 'mkdir -p ~/.openclaw/workspace ~/work &&
    cp /seed/openclaw.json5 ~/.openclaw/openclaw.json &&
    cp /seed/AGENTS.md ~/.openclaw/workspace/AGENTS.md && cp /seed/gitconfig ~/.gitconfig'
# Claude Code, installed into the same volume.
docker run --rm -v raccoon-openclaw-home:/home/node --entrypoint sh $IMAGE \
  -c 'curl -fsSL https://claude.ai/install.sh | bash'
```

### 4. Claude sign-in

OpenClaw does not pass `CLAUDE_CODE_OAUTH_TOKEN` to Claude Code, so the token is stored as an
OpenClaw Anthropic profile. This only works while the Gateway is stopped:

```bash
grep '^CLAUDE_CODE_OAUTH_TOKEN=' deploy/openclaw/openclaw.env | cut -d= -f2- |
  docker run --rm -i --network none --env-file deploy/openclaw/openclaw.env -v raccoon-openclaw-home:/home/node \
  --entrypoint node $IMAGE /app/openclaw.mjs models auth paste-token --provider anthropic
```

### 5. Start the Gateway

```bash
docker run -d --name raccoon-openclaw --restart unless-stopped --network host --memory 3g \
  --env-file deploy/openclaw/openclaw.env -v raccoon-openclaw-home:/home/node $IMAGE
OC="docker exec raccoon-openclaw node /app/openclaw.mjs"
$OC models status        # "anthropic via claude-cli ... status=usable"
$OC mcp probe open-raccoon   # "6 tools"
```

The dashboard is at `http://127.0.0.1:18789` with `OPENCLAW_GATEWAY_TOKEN`. Chats opened from the
Claude Code session list use Claude Code's own login, which this setup does not have; start a new chat instead.

### 6. Intake job

```bash
$OC automations create "*/30 * * * *" --name "Open Raccoon intake: GitHub issues" --agent main \
  --session isolated --message "$(cat deploy/openclaw/intake-prompt.local.txt)"
$OC automations list                       # note the job id
$OC automations edit <job-id> --no-deliver # no chat channel, so no delivery; otherwise every run "fails"
$OC automations run <job-id>               # run once now
```

OpenClaw also creates a daily "Memory Dreaming Promotion" job that uses Claude; disable it with
`$OC automations disable <its-id>` if you don't want it.

### 7. Try it

Open an issue in the repository, run the intake job, approve the task on the board, then approve the finish
when it is Ready. OpenClaw opens the pull request.

### Security

The OpenClaw container holds the GitHub token, the Claude token, and runs code from the repositories.
The intake agent reads issue text that anyone can write on a public repository. Use it on repositories you
trust, or limit the intake to issues with a label only you can set.

## Develop

The host has no Python 3.14, so everything runs in the dev image:

```bash
docker build --target dev -t open-raccoon-v2:dev .
./scripts/dev.sh python -m pytest            # unit + integration (starts a throwaway PostgreSQL)
./scripts/dev.sh ruff check . && ./scripts/dev.sh ruff format .
cd frontend && npm run dev                    # UI on :5173, proxies /api to :8000
```

`scripts/fake_openclaw.py` stands in for the Gateway: it accepts the webhook and answers through the MCP
tools. `python scripts/fake_openclaw.py propose "Title"` proposes a task like the intake job would.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems privately: [SECURITY.md](SECURITY.md).
