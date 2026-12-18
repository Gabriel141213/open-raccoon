from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TaskStatus(StrEnum):
    BACKLOG = "backlog"
    STACK = "stack"
    WORKING = "working"
    READY = "ready"
    FINISHING = "finishing"
    DONE = "done"
    STUCK = "stuck"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


ACTIVE_STATUSES = frozenset({TaskStatus.WORKING, TaskStatus.FINISHING})
CLOSED_STATUSES = frozenset({TaskStatus.DONE, TaskStatus.REJECTED, TaskStatus.CANCELLED})


class Phase(StrEnum):
    WORK = "work"
    FINISH = "finish"


class Run(BaseModel):
    """One OpenClaw run of a task. A new run replaces the work token."""

    model_config = ConfigDict(frozen=True)

    number: int
    phase: Phase
    work_token: str
    started_at: datetime
    last_report_at: datetime


class TaskDraft(BaseModel):
    """A task before the repository gives it a number."""

    model_config = ConfigDict(frozen=True)

    title: str
    description: str
    source: str
    source_ref: str | None
    repository: str | None
    status: TaskStatus
    position: float
    created_at: datetime


class Task(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    number: int
    title: str
    description: str
    source: str
    source_ref: str | None
    repository: str | None
    status: TaskStatus
    position: float
    run: Run | None = None
    stuck_from: Phase | None = None
    stuck_reason: str | None = None
    result_summary: str | None = None
    result_branch: str | None = None
    result_links: list[str] = Field(default_factory=list)
    final_link: str | None = None
    version: int = 1
    created_at: datetime
    updated_at: datetime

    @property
    def display_id(self) -> str:
        return f"T-{self.number}"

    @property
    def session_key(self) -> str:
        # The same session for every run of a task, so OpenClaw keeps its context.
        return f"raccoon:{self.display_id}"
