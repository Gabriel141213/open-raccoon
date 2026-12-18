from datetime import datetime

from open_raccoon.domain.exceptions import InvalidMove
from open_raccoon.domain.models import Task, TaskStatus

S = TaskStatus

ALLOWED_MOVES: dict[TaskStatus, frozenset[TaskStatus]] = {
    S.BACKLOG: frozenset({S.STACK, S.REJECTED, S.CANCELLED}),
    S.STACK: frozenset({S.WORKING, S.CANCELLED}),
    S.WORKING: frozenset({S.READY, S.STUCK, S.CANCELLED}),
    S.READY: frozenset({S.FINISHING, S.STACK, S.CANCELLED}),
    S.FINISHING: frozenset({S.DONE, S.STUCK, S.CANCELLED}),
    S.STUCK: frozenset({S.STACK, S.FINISHING, S.CANCELLED}),
    S.DONE: frozenset(),
    S.REJECTED: frozenset(),
    S.CANCELLED: frozenset(),
}


def can_move(current: TaskStatus, target: TaskStatus) -> bool:
    return target in ALLOWED_MOVES[current]


def move(task: Task, target: TaskStatus, now: datetime, **changes: object) -> Task:
    if not can_move(task.status, target):
        raise InvalidMove(f"{task.display_id} is {task.status}; it cannot become {target}")
    return task.model_copy(update={"status": target, "updated_at": now, **changes})
