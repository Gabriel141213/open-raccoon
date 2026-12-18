from open_raccoon.application.interfaces import ITaskRepository
from open_raccoon.application.use_cases.tasks import load_task
from open_raccoon.domain.models import Task, TaskEvent


class TaskQueries:
    def __init__(self, tasks: ITaskRepository) -> None:
        self._tasks = tasks

    async def list_tasks(self) -> list[Task]:
        return await self._tasks.list_all()

    async def task_with_events(self, display_id: str) -> tuple[Task, list[TaskEvent]]:
        task = await load_task(self._tasks, display_id)
        return task, await self._tasks.list_events(task)
