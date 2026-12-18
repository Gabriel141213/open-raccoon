from open_raccoon.application.exceptions import TaskNotFound
from open_raccoon.application.interfaces import ISourceRepository
from open_raccoon.domain.models import FinalAction, Source


class ManageSources:
    def __init__(self, sources: ISourceRepository) -> None:
        self._sources = sources

    async def list_all(self) -> list[Source]:
        return sorted(await self._sources.list_all(), key=lambda s: s.name.lower())

    async def update(
        self, name: str, approve_start: bool, approve_finish: bool, final_action: FinalAction
    ) -> Source:
        current = await self._sources.get(name)
        if current is None:
            raise TaskNotFound(f"No source {name}")
        updated = current.model_copy(
            update={
                "approve_start": approve_start,
                "approve_finish": approve_finish,
                "final_action": final_action,
            }
        )
        await self._sources.save(updated)
        return updated
