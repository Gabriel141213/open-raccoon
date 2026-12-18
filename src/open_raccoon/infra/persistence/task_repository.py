import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Row, insert, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from open_raccoon.application.exceptions import ConcurrentChange
from open_raccoon.application.interfaces import ITaskRepository
from open_raccoon.domain.models import Phase, Run, Task, TaskDraft, TaskEvent, TaskStatus
from open_raccoon.domain.models.event import Actor, EventKind
from open_raccoon.infra.persistence.tables import agent_replies, task_events, tasks


def _run_from_row(row: Row[Any]) -> Run | None:
    if row.run_number is None:
        return None
    return Run(
        number=row.run_number,
        phase=Phase(row.run_phase),
        work_token=row.run_token,
        started_at=row.run_started_at,
        last_report_at=row.run_last_report_at,
    )


def _task_from_row(row: Row[Any]) -> Task:
    return Task(
        id=row.id,
        number=row.number,
        title=row.title,
        description=row.description,
        source=row.source,
        source_ref=row.source_ref,
        repository=row.repository,
        status=TaskStatus(row.status),
        position=row.position,
        run=_run_from_row(row),
        stuck_from=Phase(row.stuck_from) if row.stuck_from else None,
        stuck_reason=row.stuck_reason,
        result_summary=row.result_summary,
        result_branch=row.result_branch,
        result_links=list(row.result_links or []),
        final_link=row.final_link,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _task_values(task: Task) -> dict[str, Any]:
    run = task.run
    return {
        "title": task.title,
        "description": task.description,
        "source": task.source,
        "source_ref": task.source_ref,
        "repository": task.repository,
        "status": task.status.value,
        "position": task.position,
        "run_number": run.number if run else None,
        "run_phase": run.phase.value if run else None,
        "run_token": run.work_token if run else None,
        "run_started_at": run.started_at if run else None,
        "run_last_report_at": run.last_report_at if run else None,
        "stuck_from": task.stuck_from.value if task.stuck_from else None,
        "stuck_reason": task.stuck_reason,
        "result_summary": task.result_summary,
        "result_branch": task.result_branch,
        "result_links": task.result_links,
        "final_link": task.final_link,
        "updated_at": task.updated_at,
    }


def _event_values(task_id: uuid.UUID, event: TaskEvent) -> dict[str, Any]:
    return {
        "task_id": task_id,
        "kind": event.kind.value,
        "actor": event.actor.value,
        "text": event.text,
        "at": event.at,
    }


class SqlTaskRepository(ITaskRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add(self, draft: TaskDraft, event: TaskEvent) -> Task:
        task_id = uuid.uuid4()
        values = {
            **draft.model_dump(),
            "id": task_id,
            "status": draft.status.value,
            "result_links": [],
            "version": 1,
            "updated_at": draft.created_at,
        }
        async with self._engine.begin() as connection:
            row = (await connection.execute(insert(tasks).values(values).returning(tasks))).one()
            await connection.execute(insert(task_events).values(_event_values(task_id, event)))
        return _task_from_row(row)

    async def get(self, number: int) -> Task | None:
        return await self._one(select(tasks).where(tasks.c.number == number))

    async def find_by_source_ref(self, source: str, source_ref: str) -> Task | None:
        return await self._one(
            select(tasks).where(tasks.c.source == source, tasks.c.source_ref == source_ref)
        )

    async def save(
        self, task: Task, events: list[TaskEvent], reply: tuple[str, dict[str, Any]] | None = None
    ) -> Task:
        statement = (
            update(tasks)
            .where(tasks.c.id == task.id, tasks.c.version == task.version)
            .values(**_task_values(task), version=task.version + 1)
            .returning(tasks)
        )
        async with self._engine.begin() as connection:
            row = (await connection.execute(statement)).one_or_none()
            if row is None:
                raise ConcurrentChange(f"{task.display_id} changed while this request was handled; try again")
            await self._insert_events(connection, task.id, events)
            await self._insert_reply(connection, task.id, reply, task.updated_at)
        return _task_from_row(row)

    async def add_event(self, task: Task, event: TaskEvent) -> None:
        async with self._engine.begin() as connection:
            await self._insert_events(connection, task.id, [event])

    async def list_all(self) -> list[Task]:
        return await self._many(select(tasks).order_by(tasks.c.number))

    async def list_with_status(self, statuses: frozenset[TaskStatus]) -> list[Task]:
        wanted = [status.value for status in statuses]
        return await self._many(select(tasks).where(tasks.c.status.in_(wanted)).order_by(tasks.c.position))

    async def list_events(self, task: Task) -> list[TaskEvent]:
        statement = select(task_events).where(task_events.c.task_id == task.id).order_by(task_events.c.id)
        async with self._engine.connect() as connection:
            rows = (await connection.execute(statement)).all()
        return [TaskEvent(kind=EventKind(r.kind), actor=Actor(r.actor), text=r.text, at=r.at) for r in rows]

    async def find_reply(self, key: str) -> dict[str, Any] | None:
        async with self._engine.connect() as connection:
            row = (
                await connection.execute(select(agent_replies.c.reply).where(agent_replies.c.key == key))
            ).one_or_none()
        return dict(row.reply) if row else None

    @staticmethod
    async def _insert_events(
        connection: AsyncConnection, task_id: uuid.UUID, events: list[TaskEvent]
    ) -> None:
        if events:
            await connection.execute(insert(task_events), [_event_values(task_id, e) for e in events])

    @staticmethod
    async def _insert_reply(
        connection: AsyncConnection,
        task_id: uuid.UUID,
        reply: tuple[str, dict[str, Any]] | None,
        at: datetime,
    ) -> None:
        if reply:
            key, body = reply
            await connection.execute(
                insert(agent_replies).values(key=key, task_id=task_id, reply=body, created_at=at)
            )

    async def _one(self, statement: Any) -> Task | None:
        async with self._engine.connect() as connection:
            row = (await connection.execute(statement)).one_or_none()
        return _task_from_row(row) if row else None

    async def _many(self, statement: Any) -> list[Task]:
        async with self._engine.connect() as connection:
            rows = (await connection.execute(statement)).all()
        return [_task_from_row(row) for row in rows]
