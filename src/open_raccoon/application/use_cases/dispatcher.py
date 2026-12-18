from datetime import timedelta

import structlog

from open_raccoon.application.exceptions import ConcurrentChange
from open_raccoon.application.interfaces import IClock, IEventPublisher, ITaskRepository
from open_raccoon.application.use_cases.run_starter import RunStarter
from open_raccoon.domain.models import ACTIVE_STATUSES, Actor, EventKind, Task, TaskEvent, TaskStatus
from open_raccoon.domain.services.runs import is_silent, mark_stuck

log = structlog.get_logger()


class Dispatcher:
    """Starts stack tasks when slots are free, and marks silent runs stuck. Never retries."""

    def __init__(
        self,
        tasks: ITaskRepository,
        runs: RunStarter,
        clock: IClock,
        events: IEventPublisher,
        max_parallel: int,
        stuck_after: timedelta,
    ) -> None:
        self._tasks = tasks
        self._runs = runs
        self._clock = clock
        self._events = events
        self._max_parallel = max_parallel
        self._stuck_after = stuck_after

    async def tick(self) -> None:
        await self.mark_silent_runs_stuck()
        await self.start_waiting_tasks()

    async def start_waiting_tasks(self) -> int:
        active = await self._tasks.list_with_status(ACTIVE_STATUSES)
        free = self._max_parallel - len(active)
        stack = sorted(
            await self._tasks.list_with_status(frozenset({TaskStatus.STACK})), key=lambda t: t.position
        )
        started = 0
        for task in stack[: max(free, 0)]:
            started += await self._start_one(task)
        return started

    async def mark_silent_runs_stuck(self) -> int:
        now = self._clock.now()
        silent = [
            t
            for t in await self._tasks.list_with_status(ACTIVE_STATUSES)
            if is_silent(t, now, self._stuck_after)
        ]
        for task in silent:
            await self._mark_silent(task)
        return len(silent)

    async def _start_one(self, task: Task) -> int:
        try:
            await self._runs.start_work(task)
        except ConcurrentChange:
            log.info("dispatch_skipped_changed_task", task=task.display_id)
            return 0
        return 1

    async def _mark_silent(self, task: Task) -> None:
        now = self._clock.now()
        minutes = int(self._stuck_after.total_seconds() // 60)
        reason = f"No report from OpenClaw for {minutes} minutes"
        event = TaskEvent(kind=EventKind.STUCK, actor=Actor.OPEN_RACCOON, text=reason, at=now)
        try:
            saved = await self._tasks.save(mark_stuck(task, reason, now), [event])
        except ConcurrentChange:
            return
        self._events.task_changed(saved.display_id)
