from open_raccoon.application.exceptions import TaskNotFound
from open_raccoon.application.interfaces import ITaskRepository
from open_raccoon.domain.models import Task


def parse_display_id(display_id: str) -> int:
    text = display_id.strip().upper().removeprefix("T-")
    if not text.isdigit():
        raise TaskNotFound(f"No task {display_id}")
    return int(text)


async def load_task(tasks: ITaskRepository, display_id: str) -> Task:
    task = await tasks.get(parse_display_id(display_id))
    if task is None:
        raise TaskNotFound(f"No task {display_id}")
    return task
