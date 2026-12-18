import httpx
import structlog

from open_raccoon.application.exceptions import OpenClawRejected
from open_raccoon.application.interfaces import IOpenClawClient, RunRequest

log = structlog.get_logger()


class HttpOpenClawClient(IOpenClawClient):
    """Starts runs through the OpenClaw Gateway webhook (POST /hooks/agent)."""

    def __init__(self, hook_url: str, hook_token: str, agent_id: str, http: httpx.AsyncClient) -> None:
        self._hook_url = hook_url
        self._hook_token = hook_token
        self._agent_id = agent_id
        self._http = http

    async def start_run(self, request: RunRequest) -> None:
        payload = {
            "message": request.message,
            "name": request.name,
            "agentId": self._agent_id,
            "sessionKey": request.session_key,
            # Persistent: every run of a task continues the same OpenClaw session.
            "sessionMode": "persistent",
            "deliver": False,
        }
        headers = {"Authorization": f"Bearer {self._hook_token}", "Idempotency-Key": request.idempotency_key}
        try:
            response = await self._http.post(self._hook_url, json=payload, headers=headers, timeout=30)
        except httpx.HTTPError as error:
            log.warning("openclaw_unreachable", session=request.session_key, error=type(error).__name__)
            raise OpenClawRejected(f"could not reach OpenClaw ({type(error).__name__})") from error
        if response.is_success:
            log.info("openclaw_run_accepted", session=request.session_key)
            return
        log.warning("openclaw_run_refused", session=request.session_key, status=response.status_code)
        raise OpenClawRejected(f"HTTP {response.status_code}: {response.text[:300]}")
