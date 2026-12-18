from abc import ABC, abstractmethod

from pydantic import BaseModel, ConfigDict


class RunRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    session_key: str
    name: str
    message: str
    idempotency_key: str


class IOpenClawClient(ABC):
    @abstractmethod
    async def start_run(self, request: RunRequest) -> None:
        """Hands a run to OpenClaw. Raises OpenClawRejected if it is not accepted."""
