from abc import ABC, abstractmethod
from typing import Any

from open_raccoon.domain.models import Task, TaskDraft, TaskEvent, TaskStatus


class ITaskRepository(ABC):
    @abstractmethod
    async def add(self, draft: TaskDraft, event: TaskEvent) -> Task: ...

    @abstractmethod
    async def get(self, number: int) -> Task | None: ...

    @abstractmethod
    async def find_by_source_ref(self, source: str, source_ref: str) -> Task | None: ...

    @abstractmethod
    async def save(
        self, task: Task, events: list[TaskEvent], reply: tuple[str, dict[str, Any]] | None = None
    ) -> Task:
        """Stores the task if nobody changed it since it was read; raises ConcurrentChange otherwise.
        `reply` stores an idempotent answer under a key in the same transaction."""

    @abstractmethod
    async def add_event(self, task: Task, event: TaskEvent) -> None: ...

    @abstractmethod
    async def list_all(self) -> list[Task]: ...

    @abstractmethod
    async def list_with_status(self, statuses: frozenset[TaskStatus]) -> list[Task]: ...

    @abstractmethod
    async def list_events(self, task: Task) -> list[TaskEvent]: ...

    @abstractmethod
    async def find_reply(self, key: str) -> dict[str, Any] | None: ...
