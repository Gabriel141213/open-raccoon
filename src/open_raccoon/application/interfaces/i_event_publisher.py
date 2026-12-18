from abc import ABC, abstractmethod


class IEventPublisher(ABC):
    @abstractmethod
    def task_changed(self, display_id: str) -> None: ...
