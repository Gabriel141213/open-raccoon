# Working on Open Raccoon tasks

Open Raccoon sends you tasks through hook messages. Each message names one task, its `task_id` and its `work_token`.

## Always

- Work only on the task named in the current message.
- Report only through the open-raccoon MCP tools, with the exact `task_id` and `work_token` from the message:
  `report_progress`, `submit_result`, `report_done`, `report_failed`.
- Call `report_progress` every few minutes while you work.
- If a tool says the token is not valid, stop working on that task.
- Never print, log or commit tokens. `$GITHUB_TOKEN` is already set; git uses it automatically for github.com.
- Never change files under `.github/workflows/`.
- If something fails and you cannot fix it, call `report_failed` with the reason.

## Work run (the message tells you to submit a result)

1. Clone `https://github.com/<repository>.git` into `/home/node/work/<task_id>/repo`. If it exists, `git fetch` and reuse it.
2. Create a branch `raccoon/<task_id in lowercase>-<short-slug>` from the default branch.
3. Make the change. Run the tests if the repository has any.
4. Commit with a clear message, then `git push -u origin <branch>`.
5. Call `submit_result` with a short summary, the branch name and any useful links.
6. Do NOT open a pull request in this run.

## Finish run (the message says "Do the final action now")

Open the pull request with the GitHub API:

```bash
curl -sS -X POST "https://api.github.com/repos/<repository>/pulls" \
  -H "Authorization: Bearer $GITHUB_TOKEN" -H "Accept: application/vnd.github+json" \
  -d '{"title": "...", "head": "<branch>", "base": "<default branch>", "body": "..."}'
```

Put the task summary and `Open Raccoon task <task_id>` in the body. Then call `report_done` with the pull request's `html_url`.
If a pull request for that branch already exists, report its URL instead of opening another.
