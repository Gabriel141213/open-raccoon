from open_raccoon.application.interfaces import IClock, IEventPublisher, ITaskRepository
from open_raccoon.application.use_cases.run_starter import RunStarter
from open_raccoon.application.use_cases.tasks import load_task
from open_raccoon.domain.exceptions import InvalidMove
from open_raccoon.domain.models import Actor, EventKind, Phase, Task, TaskEvent, TaskStatus
from open_raccoon.domain.services.stack import bottom_position, position_between, top_position
from open_raccoon.domain.services.transitions import move

STACK = frozenset({TaskStatus.STACK})


class BoardActions:
    """What the user does on the board."""

    def __init__(
        self, tasks: ITaskRepository, runs: RunStarter, clock: IClock, events: IEventPublisher
    ) -> None:
        self._tasks = tasks
        self._runs = runs
        self._clock = clock
        self._events = events

    async def approve(self, display_id: str) -> Task:
        task = await load_task(self._tasks, display_id)
        position = bottom_position(await self._stack_positions())
        return await self._change(task, TaskStatus.STACK, EventKind.APPROVED, "Approved", position=position)

    async def reject(self, display_id: str) -> Task:
        task = await load_task(self._tasks, display_id)
        return await self._change(task, TaskStatus.REJECTED, EventKind.REJECTED, "Rejected")

    async def cancel(self, display_id: str) -> Task:
        task = await load_task(self._tasks, display_id)
        # The run's token stays on the task but is refused from now on, so OpenClaw is told to stop.
        return await self._change(task, TaskStatus.CANCELLED, EventKind.CANCELLED, "Cancelled")

    async def send_back(self, display_id: str, note: str) -> Task:
        task = await load_task(self._tasks, display_id)
        if task.status != TaskStatus.READY:
            raise InvalidMove(f"{task.display_id} is {task.status}; only ready tasks can be sent back")
        position = top_position(await self._stack_positions())
        now = self._clock.now()
        events = [TaskEvent(kind=EventKind.NOTE, actor=Actor.YOU, text=note.strip(), at=now)]
        saved = await self._tasks.save(move(task, TaskStatus.STACK, now, position=position), events)
        self._events.task_changed(saved.display_id)
        return saved

    async def approve_finish(self, display_id: str) -> Task:
        task = await load_task(self._tasks, display_id)
        if task.status != TaskStatus.READY:
            raise InvalidMove(f"{task.display_id} is {task.status}; only ready tasks can be finished")
        await self._tasks.add_event(task, self._event(EventKind.FINISH_APPROVED, "Approved the finish"))
        return await self._runs.start_finish(task)

    async def retry(self, display_id: str) -> Task:
        task = await load_task(self._tasks, display_id)
        if task.status != TaskStatus.STUCK:
            raise InvalidMove(f"{task.display_id} is {task.status}; only stuck tasks can be retried")
        if task.stuck_from == Phase.FINISH:
            await self._tasks.add_event(task, self._event(EventKind.RETRIED, "Retried the finish"))
            return await self._runs.start_finish(task)
        position = top_position(await self._stack_positions())
        return await self._change(task, TaskStatus.STACK, EventKind.RETRIED, "Retried", position=position)

    async def reorder(self, display_id: str, before_id: str | None, after_id: str | None) -> Task:
        """Places a stack task right above `before_id`, or right below `after_id`."""
        task = await load_task(self._tasks, display_id)
        stack = sorted(await self._tasks.list_with_status(STACK), key=lambda t: t.position)
        if task.status != TaskStatus.STACK:
            raise InvalidMove(f"{task.display_id} is not in the stack")
        others = [t for t in stack if t.id != task.id]
        position = self._position_near(others, before_id, after_id)
        saved = await self._tasks.save(task.model_copy(update={"position": position}), [])
        self._events.task_changed(saved.display_id)
        return saved

    @staticmethod
    def _position_near(others: list[Task], before_id: str | None, after_id: str | None) -> float:
        ids = [t.display_id for t in others]
        anchor = before_id or after_id
        if anchor not in ids:
            raise InvalidMove(f"{anchor} is not in the stack")
        index = ids.index(anchor) if before_id else ids.index(anchor) + 1
        above = others[index - 1].position if index > 0 else None
        below = others[index].position if index < len(others) else None
        return position_between(above, below)

    async def _stack_positions(self) -> list[float]:
        return [t.position for t in await self._tasks.list_with_status(STACK)]

    async def _change(
        self, task: Task, target: TaskStatus, kind: EventKind, text: str, **changes: object
    ) -> Task:
        now = self._clock.now()
        saved = await self._tasks.save(move(task, target, now, **changes), [self._event(kind, text)])
        self._events.task_changed(saved.display_id)
        return saved

    def _event(self, kind: EventKind, text: str) -> TaskEvent:
        return TaskEvent(kind=kind, actor=Actor.YOU, text=text, at=self._clock.now())
