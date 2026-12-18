from open_raccoon.domain.models import FinalAction, Task

FINAL_ACTION_INSTRUCTIONS = {
    FinalAction.OPEN_PULL_REQUEST: (
        "Open a pull request from the branch you reported, with a clear title and description."
    ),
    FinalAction.COMMENT_ON_SOURCE: "Post a comment on the original item ({ref}) summarising what was done.",
    FinalAction.WRITE_REPORT: "Write a short report of what was done. Put it in the note of report_done.",
}


def _task_block(task: Task) -> str:
    lines = [
        f"Task: {task.display_id} — {task.title}",
        f"Repository: {task.repository or 'not specified'}",
        f"Source: {task.source}" + (f" ({task.source_ref})" if task.source_ref else ""),
        "",
        "Description:",
        task.description or "(none)",
    ]
    return "\n".join(lines)


def _token_block(task: Task, work_token: str) -> str:
    return (
        f'Report only through the open-raccoon MCP tools, always with task_id "{task.display_id}" '
        f'and work_token "{work_token}".\n'
        "If a tool says the token is not valid, stop: the task was cancelled or started again."
    )


def work_message(task: Task, work_token: str, notes: list[str], stuck_after_minutes: int) -> str:
    parts = [
        "You are working on one Open Raccoon task. Work only on this task in this session.",
        _task_block(task),
    ]
    if notes:
        parts.append("Notes from the reviewer, newest last:\n" + "\n".join(f"- {n}" for n in notes))
    parts.append(_token_block(task, work_token))
    parts.append(
        "Rules:\n"
        f"- Call report_progress at least every {max(stuck_after_minutes // 2, 1)} minutes. "
        f"After {stuck_after_minutes} silent minutes the task is marked stuck.\n"
        "- When the work is ready for review, call submit_result with a summary, the branch and links.\n"
        "- Do not do the final action yet (for example, do not open a pull request). You will be told when.\n"
        "- If you cannot finish, call report_failed with the reason."
    )
    return "\n\n".join(parts)


def finish_message(task: Task, work_token: str, final_action: FinalAction) -> str:
    action = FINAL_ACTION_INSTRUCTIONS[final_action].format(ref=task.source_ref or "the source")
    result = task.result_summary or "(no summary)"
    branch = task.result_branch or "(not reported)"
    return "\n\n".join(
        [
            f"The work on {task.display_id} was approved. Do the final action now.",
            _task_block(task),
            f"Your result: {result}\nBranch: {branch}",
            f"Final action: {action}",
            _token_block(task, work_token),
            "When it is done, call report_done with the link. If it fails, call report_failed.",
        ]
    )
