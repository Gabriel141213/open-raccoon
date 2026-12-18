from open_raccoon.application.exceptions import OpenClawRejected
from open_raccoon.application.interfaces import (
    IClock,
    IEventPublisher,
    IOpenClawClient,
    ISourceRepository,
    ITaskRepository,
    ITokenGenerator,
    RunRequest,
)
from open_raccoon.domain.models import Actor, EventKind, Phase, Task, TaskEvent, new_source
from open_raccoon.domain.services.messages import finish_message, work_message
from open_raccoon.domain.services.runs import mark_stuck, start_run


class RunStarter:
    """Starts work and finish runs in the task's own OpenClaw session."""

    def __init__(
        self,
        tasks: ITaskRepository,
        sources: ISourceRepository,
        openclaw: IOpenClawClient,
        tokens: ITokenGenerator,
        clock: IClock,
        events: IEventPublisher,
        stuck_after_minutes: int,
    ) -> None:
        self._tasks = tasks
        self._sources = sources
        self._openclaw = openclaw
        self._tokens = tokens
        self._clock = clock
        self._events = events
        self._stuck_after_minutes = stuck_after_minutes

    async def start_work(self, task: Task) -> Task:
        started = await self._start(task, Phase.WORK, "Started the work run")
        notes = await self._notes(started)
        message = work_message(started, self._token(started), notes, self._stuck_after_minutes)
        return await self._hand_over(started, message)

    async def start_finish(self, task: Task) -> Task:
        started = await self._start(task, Phase.FINISH, "Started the finish run")
        source = await self._sources.get_or_create(new_source(started.source))
        message = finish_message(started, self._token(started), source.final_action)
        return await self._hand_over(started, message)

    async def _start(self, task: Task, phase: Phase, text: str) -> Task:
        now = self._clock.now()
        running = start_run(task, phase, self._tokens.new_work_token(), now)
        run_number = running.run.number if running.run else 1
        event = TaskEvent(
            kind=EventKind.RUN_STARTED,
            actor=Actor.OPEN_RACCOON,
            text=f"{text} in session {running.session_key}, run {run_number}",
            at=now,
        )
        return await self._tasks.save(running, [event])

    async def _hand_over(self, task: Task, message: str) -> Task:
        assert task.run is not None
        request = RunRequest(
            session_key=task.session_key,
            name=f"Open Raccoon {task.display_id}",
            message=message,
            idempotency_key=f"{task.id}:{task.run.number}",
        )
        try:
            await self._openclaw.start_run(request)
        except OpenClawRejected as error:
            return await self._stuck(task, f"OpenClaw did not accept the run: {error}")
        self._events.task_changed(task.display_id)
        return task

    async def _stuck(self, task: Task, reason: str) -> Task:
        now = self._clock.now()
        event = TaskEvent(kind=EventKind.STUCK, actor=Actor.OPEN_RACCOON, text=reason, at=now)
        stuck = await self._tasks.save(mark_stuck(task, reason, now), [event])
        self._events.task_changed(stuck.display_id)
        return stuck

    async def _notes(self, task: Task) -> list[str]:
        events = await self._tasks.list_events(task)
        return [event.text for event in events if event.kind == EventKind.NOTE]

    @staticmethod
    def _token(task: Task) -> str:
        assert task.run is not None
        return task.run.work_token
