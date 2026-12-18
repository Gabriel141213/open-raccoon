from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Actor(StrEnum):
    YOU = "you"
    OPENCLAW = "openclaw"
    OPEN_RACCOON = "open_raccoon"


class EventKind(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    MOVED = "moved"
    RUN_STARTED = "run_started"
    PROGRESS = "progress"
    RESULT = "result"
    NOTE = "note"
    FINISH_APPROVED = "finish_approved"
    DONE = "done"
    FAILED = "failed"
    STUCK = "stuck"
    RETRIED = "retried"
    CANCELLED = "cancelled"
    REFUSED_UPDATE = "refused_update"


class TaskEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: EventKind
    actor: Actor
    text: str
    at: datetime
