import asyncio
import secrets
from datetime import UTC, datetime

from open_raccoon.application.interfaces import IClock, IEventPublisher, ITokenGenerator


class SystemClock(IClock):
    def now(self) -> datetime:
        return datetime.now(UTC)


class SecretTokenGenerator(ITokenGenerator):
    def new_work_token(self) -> str:
        return f"wt_{secrets.token_urlsafe(24)}"


class InProcessEventPublisher(IEventPublisher):
    """Fans task changes out to the browser streams of this process."""

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue[str]] = set()

    def task_changed(self, display_id: str) -> None:
        for queue in list(self._queues):
            queue.put_nowait(display_id)

    def subscribe(self) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=1000)
        self._queues.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[str]) -> None:
        self._queues.discard(queue)
