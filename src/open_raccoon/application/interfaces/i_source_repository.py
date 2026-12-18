from abc import ABC, abstractmethod

from open_raccoon.domain.models import Source


class ISourceRepository(ABC):
    @abstractmethod
    async def get(self, name: str) -> Source | None: ...

    @abstractmethod
    async def get_or_create(self, source: Source) -> Source: ...

    @abstractmethod
    async def list_all(self) -> list[Source]: ...

    @abstractmethod
    async def save(self, source: Source) -> None: ...
