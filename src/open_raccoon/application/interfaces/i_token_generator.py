from abc import ABC, abstractmethod


class ITokenGenerator(ABC):
    @abstractmethod
    def new_work_token(self) -> str: ...
