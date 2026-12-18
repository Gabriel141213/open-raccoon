from datetime import UTC, datetime, timedelta

from open_raccoon.application.exceptions import OpenClawRejected
from open_raccoon.application.interfaces import (
    IClock,
    IEventPublisher,
    IOpenClawClient,
    ITokenGenerator,
    RunRequest,
)


class FakeClock(IClock):
    def __init__(self) -> None:
        self.current = datetime(2026, 12, 17, 9, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, minutes: float) -> None:
        self.current += timedelta(minutes=minutes)


class SequentialTokens(ITokenGenerator):
    def __init__(self) -> None:
        self.count = 0

    def new_work_token(self) -> str:
        self.count += 1
        return f"wt_test_{self.count}"


class FakeOpenClaw(IOpenClawClient):
    """Stands in for the Gateway webhook: records every run it is handed."""

    def __init__(self) -> None:
        self.requests: list[RunRequest] = []
        self.refuse_with: str | None = None

    async def start_run(self, request: RunRequest) -> None:
        if self.refuse_with:
            raise OpenClawRejected(self.refuse_with)
        self.requests.append(request)

    @property
    def last(self) -> RunRequest:
        return self.requests[-1]

    def token_for(self, session_key: str) -> str:
        message = next(r.message for r in reversed(self.requests) if r.session_key == session_key)
        return message.split('work_token "')[1].split('"')[0]


class RecordingPublisher(IEventPublisher):
    def __init__(self) -> None:
        self.changed: list[str] = []

    def task_changed(self, display_id: str) -> None:
        self.changed.append(display_id)
