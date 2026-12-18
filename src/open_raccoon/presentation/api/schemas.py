from datetime import datetime

from pydantic import BaseModel, Field

from open_raccoon.domain.models import FinalAction, Source, Task, TaskEvent


class TaskOut(BaseModel):
    id: str
    title: str
    description: str
    source: str
    source_ref: str | None
    repository: str | None
    status: str
    position: float
    session_key: str
    run_number: int | None
    run_phase: str | None
    run_started_at: datetime | None
    last_report_at: datetime | None
    stuck_from: str | None
    stuck_reason: str | None
    result_summary: str | None
    result_branch: str | None
    result_links: list[str]
    final_link: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, task: Task) -> TaskOut:
        run = task.run
        return cls(
            id=task.display_id,
            title=task.title,
            description=task.description,
            source=task.source,
            source_ref=task.source_ref,
            repository=task.repository,
            status=task.status.value,
            position=task.position,
            session_key=task.session_key,
            run_number=run.number if run else None,
            run_phase=run.phase.value if run else None,
            run_started_at=run.started_at if run else None,
            last_report_at=run.last_report_at if run else None,
            stuck_from=task.stuck_from.value if task.stuck_from else None,
            stuck_reason=task.stuck_reason,
            result_summary=task.result_summary,
            result_branch=task.result_branch,
            result_links=task.result_links,
            final_link=task.final_link,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )


class EventOut(BaseModel):
    kind: str
    actor: str
    text: str
    at: datetime

    @classmethod
    def of(cls, event: TaskEvent) -> EventOut:
        return cls(kind=event.kind.value, actor=event.actor.value, text=event.text, at=event.at)


class TaskDetailOut(BaseModel):
    task: TaskOut
    events: list[EventOut]


class NewTaskIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=20_000)
    repository: str | None = Field(default=None, max_length=300)


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=20_000)


class ReorderIn(BaseModel):
    before_id: str | None = None
    after_id: str | None = None


class LoginIn(BaseModel):
    token: str = Field(min_length=1, max_length=500)


class SourceOut(BaseModel):
    name: str
    approve_start: bool
    approve_finish: bool
    final_action: FinalAction

    @classmethod
    def of(cls, source: Source) -> SourceOut:
        return cls(**source.model_dump())


class SourceIn(BaseModel):
    approve_start: bool
    approve_finish: bool
    final_action: FinalAction


class StatusOut(BaseModel):
    slots_used: int
    slots_max: int
    stuck_after_minutes: int
    openclaw_hook_url: str
    openclaw_agent_id: str
    mcp_url: str
