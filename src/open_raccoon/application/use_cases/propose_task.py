from pydantic import BaseModel, ConfigDict

from open_raccoon.application.interfaces import IClock, IEventPublisher, ISourceRepository, ITaskRepository
from open_raccoon.domain.models import (
    MANUAL_SOURCE,
    Actor,
    EventKind,
    Task,
    TaskDraft,
    TaskEvent,
    TaskStatus,
    new_source,
)
from open_raccoon.domain.services.stack import bottom_position


class Proposal(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str
    description: str = ""
    source: str = MANUAL_SOURCE
    source_ref: str | None = None
    repository: str | None = None


class ProposeTask:
    """Adds a task to the backlog, or straight to the stack when its source needs no approval."""

    def __init__(
        self, tasks: ITaskRepository, sources: ISourceRepository, clock: IClock, events: IEventPublisher
    ) -> None:
        self._tasks = tasks
        self._sources = sources
        self._clock = clock
        self._events = events

    async def execute(self, proposal: Proposal, actor: Actor) -> tuple[Task, bool]:
        """Returns the task and whether it was created (False when the source item was already proposed)."""
        if proposal.source_ref:
            existing = await self._tasks.find_by_source_ref(proposal.source, proposal.source_ref)
            if existing is not None:
                return existing, False
        source = await self._sources.get_or_create(new_source(proposal.source))
        status = TaskStatus.BACKLOG if source.approve_start else TaskStatus.STACK
        stack = await self._tasks.list_with_status(frozenset({TaskStatus.STACK}))
        now = self._clock.now()
        draft = TaskDraft(
            title=proposal.title.strip(),
            description=proposal.description.strip(),
            source=source.name,
            source_ref=proposal.source_ref,
            repository=proposal.repository,
            status=status,
            position=bottom_position([t.position for t in stack]),
            created_at=now,
        )
        where = "backlog" if status == TaskStatus.BACKLOG else "stack"
        event = TaskEvent(
            kind=EventKind.PROPOSED, actor=actor, text=f"Proposed; added to the {where}", at=now
        )
        task = await self._tasks.add(draft, event)
        self._events.task_changed(task.display_id)
        return task, True
