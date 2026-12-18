from typing import Any

from open_raccoon.application.interfaces import IClock, IEventPublisher, ISourceRepository, ITaskRepository
from open_raccoon.application.use_cases.run_starter import RunStarter
from open_raccoon.application.use_cases.tasks import load_task
from open_raccoon.domain.exceptions import DomainError
from open_raccoon.domain.models import Actor, EventKind, Phase, Task, TaskEvent, TaskStatus, new_source
from open_raccoon.domain.services.runs import mark_stuck, record_report, require_current_run
from open_raccoon.domain.services.transitions import move

ANY_PHASE = frozenset({Phase.WORK, Phase.FINISH})
WORK = frozenset({Phase.WORK})
FINISH = frozenset({Phase.FINISH})


class AgentReports:
    """What OpenClaw reports. Every call is checked against the task's current work token."""

    def __init__(
        self,
        tasks: ITaskRepository,
        sources: ISourceRepository,
        runs: RunStarter,
        clock: IClock,
        events: IEventPublisher,
    ) -> None:
        self._tasks = tasks
        self._sources = sources
        self._runs = runs
        self._clock = clock
        self._events = events

    async def get_task(self, display_id: str, work_token: str) -> dict[str, Any]:
        task = await self._checked(display_id, work_token, ANY_PHASE)
        source = await self._sources.get_or_create(new_source(task.source))
        events = await self._tasks.list_events(task)
        assert task.run is not None
        return {
            "task_id": task.display_id,
            "title": task.title,
            "description": task.description,
            "repository": task.repository,
            "source": task.source,
            "source_ref": task.source_ref,
            "status": task.status.value,
            "run": task.run.phase.value,
            "final_action": source.final_action.value if task.run.phase == Phase.FINISH else None,
            "notes": [e.text for e in events if e.kind == EventKind.NOTE],
            "result_summary": task.result_summary,
            "result_branch": task.result_branch,
        }

    async def report_progress(
        self, display_id: str, work_token: str, note: str, key: str | None
    ) -> dict[str, Any]:
        if (reply := await self._replay(key)) is not None:
            return reply
        task = await self._checked(display_id, work_token, ANY_PHASE)
        now = self._clock.now()
        event = TaskEvent(
            kind=EventKind.PROGRESS, actor=Actor.OPENCLAW, text=note.strip() or "Still working", at=now
        )
        return await self._store(record_report(task, now), [event], key)

    async def submit_result(
        self,
        display_id: str,
        work_token: str,
        summary: str,
        branch: str | None,
        links: list[str],
        key: str | None,
    ) -> dict[str, Any]:
        if (reply := await self._replay(key)) is not None:
            return reply
        task = await self._checked(display_id, work_token, WORK)
        now = self._clock.now()
        ready = move(
            record_report(task, now),
            TaskStatus.READY,
            now,
            result_summary=summary.strip(),
            result_branch=branch,
            result_links=links,
        )
        event = TaskEvent(kind=EventKind.RESULT, actor=Actor.OPENCLAW, text=summary.strip(), at=now)
        reply = await self._store(ready, [event], key)
        source = await self._sources.get_or_create(new_source(task.source))
        if source.approve_finish:
            return reply
        finishing = await self._runs.start_finish(await self._reload(ready))
        return {**reply, "status": finishing.status.value, "next": "A finish run starts now in this session."}

    async def report_done(
        self, display_id: str, work_token: str, link: str | None, note: str, key: str | None
    ) -> dict[str, Any]:
        if (reply := await self._replay(key)) is not None:
            return reply
        task = await self._checked(display_id, work_token, FINISH)
        now = self._clock.now()
        done = move(record_report(task, now), TaskStatus.DONE, now, final_link=link)
        text = " ".join(part for part in [note.strip(), link or ""] if part) or "Done"
        event = TaskEvent(kind=EventKind.DONE, actor=Actor.OPENCLAW, text=text, at=now)
        return await self._store(done, [event], key)

    async def report_failed(
        self, display_id: str, work_token: str, reason: str, key: str | None
    ) -> dict[str, Any]:
        if (reply := await self._replay(key)) is not None:
            return reply
        task = await self._checked(display_id, work_token, ANY_PHASE)
        now = self._clock.now()
        text = reason.strip() or "OpenClaw reported a failure"
        event = TaskEvent(kind=EventKind.FAILED, actor=Actor.OPENCLAW, text=text, at=now)
        return await self._store(mark_stuck(task, text, now), [event], key)

    async def _checked(self, display_id: str, work_token: str, phases: frozenset[Phase]) -> Task:
        task = await load_task(self._tasks, display_id)
        try:
            require_current_run(task, work_token, phases)
        except DomainError as error:
            await self._tasks.add_event(
                task,
                TaskEvent(
                    kind=EventKind.REFUSED_UPDATE,
                    actor=Actor.OPEN_RACCOON,
                    text=f"Refused an update: {error}",
                    at=self._clock.now(),
                ),
            )
            self._events.task_changed(task.display_id)
            raise
        return task

    async def _replay(self, key: str | None) -> dict[str, Any] | None:
        return await self._tasks.find_reply(key) if key else None

    async def _store(self, task: Task, events: list[TaskEvent], key: str | None) -> dict[str, Any]:
        reply = {"task_id": task.display_id, "status": task.status.value}
        saved = await self._tasks.save(task, events, (key, reply) if key else None)
        self._events.task_changed(saved.display_id)
        return reply

    async def _reload(self, task: Task) -> Task:
        return await load_task(self._tasks, task.display_id)
