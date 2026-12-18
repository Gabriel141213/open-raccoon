from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from open_raccoon.application.interfaces import ISourceRepository
from open_raccoon.domain.models import FinalAction, Source
from open_raccoon.infra.persistence.tables import sources


def _values(source: Source) -> dict[str, object]:
    return {
        "name": source.name,
        "approve_start": source.approve_start,
        "approve_finish": source.approve_finish,
        "final_action": source.final_action.value,
    }


class SqlSourceRepository(ISourceRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def get(self, name: str) -> Source | None:
        async with self._engine.connect() as connection:
            row = (await connection.execute(select(sources).where(sources.c.name == name))).one_or_none()
        return self._from_row(row) if row else None

    async def get_or_create(self, source: Source) -> Source:
        async with self._engine.begin() as connection:
            await connection.execute(insert(sources).values(_values(source)).on_conflict_do_nothing())
        stored = await self.get(source.name)
        assert stored is not None
        return stored

    async def list_all(self) -> list[Source]:
        async with self._engine.connect() as connection:
            rows = (await connection.execute(select(sources))).all()
        return [self._from_row(row) for row in rows]

    async def save(self, source: Source) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                update(sources).where(sources.c.name == source.name).values(_values(source))
            )

    @staticmethod
    def _from_row(row: object) -> Source:
        return Source(
            name=row.name,  # type: ignore[attr-defined]
            approve_start=row.approve_start,  # type: ignore[attr-defined]
            approve_finish=row.approve_finish,  # type: ignore[attr-defined]
            final_action=FinalAction(row.final_action),  # type: ignore[attr-defined]
        )
