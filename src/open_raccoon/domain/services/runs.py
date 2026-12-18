import hmac
from datetime import datetime, timedelta

from open_raccoon.domain.exceptions import RunNotActive, WrongPhase, WrongWorkToken
from open_raccoon.domain.models import ACTIVE_STATUSES, Phase, Run, Task, TaskStatus
from open_raccoon.domain.services.transitions import move

STATUS_FOR_PHASE = {Phase.WORK: TaskStatus.WORKING, Phase.FINISH: TaskStatus.FINISHING}


def start_run(task: Task, phase: Phase, work_token: str, now: datetime) -> Task:
    number = task.run.number + 1 if task.run else 1
    run = Run(number=number, phase=phase, work_token=work_token, started_at=now, last_report_at=now)
    return move(task, STATUS_FOR_PHASE[phase], now, run=run, stuck_from=None, stuck_reason=None)


def token_matches(task: Task, work_token: str) -> bool:
    if task.run is None:
        return False
    return hmac.compare_digest(task.run.work_token.encode(), work_token.encode())


def require_current_run(task: Task, work_token: str, phases: frozenset[Phase]) -> Run:
    """The run a report belongs to. Refuses old tokens, closed tasks and the wrong phase."""
    if not token_matches(task, work_token):
        raise WrongWorkToken(
            f"This work token is not valid for {task.display_id}. Stop working on this task."
        )
    if task.status not in ACTIVE_STATUSES:
        raise RunNotActive(f"{task.display_id} is {task.status}. Stop working on this task.")
    run = task.run
    assert run is not None
    if run.phase not in phases:
        raise WrongPhase(f"{task.display_id} is in its {run.phase} run; this report does not apply.")
    return run


def record_report(task: Task, now: datetime) -> Task:
    assert task.run is not None
    run = task.run.model_copy(update={"last_report_at": now})
    return task.model_copy(update={"run": run, "updated_at": now})


def is_silent(task: Task, now: datetime, limit: timedelta) -> bool:
    if task.status not in ACTIVE_STATUSES or task.run is None:
        return False
    return now - task.run.last_report_at >= limit


def mark_stuck(task: Task, reason: str, now: datetime) -> Task:
    phase = task.run.phase if task.run else Phase.WORK
    return move(task, TaskStatus.STUCK, now, stuck_from=phase, stuck_reason=reason)
