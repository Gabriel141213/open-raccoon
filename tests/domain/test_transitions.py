import uuid
from datetime import UTC, datetime

import pytest

from open_raccoon.domain.exceptions import InvalidMove
from open_raccoon.domain.models import Task, TaskStatus
from open_raccoon.domain.services.transitions import ALLOWED_MOVES, can_move, move

NOW = datetime(2026, 12, 17, tzinfo=UTC)


def task_in(status: TaskStatus) -> Task:
    return Task(
        id=uuid.uuid4(),
        number=7,
        title="t",
        description="",
        source="Manual",
        source_ref=None,
        repository=None,
        status=status,
        position=1,
        created_at=NOW,
        updated_at=NOW,
    )


def test_every_status_has_a_rule():
    assert set(ALLOWED_MOVES) == set(TaskStatus)


def test_closed_tasks_cannot_move():
    for status in [TaskStatus.DONE, TaskStatus.REJECTED, TaskStatus.CANCELLED]:
        assert not any(can_move(status, target) for target in TaskStatus)


def test_a_task_in_the_stack_cannot_skip_to_ready():
    with pytest.raises(InvalidMove, match="T-7 is stack"):
        move(task_in(TaskStatus.STACK), TaskStatus.READY, NOW)


def test_send_back_from_ready_returns_to_the_stack():
    assert move(task_in(TaskStatus.READY), TaskStatus.STACK, NOW).status == TaskStatus.STACK
