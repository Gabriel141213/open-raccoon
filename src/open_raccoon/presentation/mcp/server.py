from collections.abc import Awaitable, Callable
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from open_raccoon.application.exceptions import ApplicationError
from open_raccoon.application.use_cases.agent_reports import AgentReports
from open_raccoon.application.use_cases.propose_task import Proposal, ProposeTask
from open_raccoon.domain.exceptions import DomainError
from open_raccoon.domain.models import Actor

INSTRUCTIONS = (
    "Open Raccoon keeps the board for work you do. Propose tasks with propose_task. "
    "When Open Raccoon starts a run it sends you a task_id and a work_token; pass both to every other tool. "
    "If a tool says the token is not valid, stop working on that task."
)


async def _as_tool_result(call: Callable[[], Awaitable[dict[str, Any]]]) -> dict[str, Any]:
    """Business refusals become tool errors with a readable message, not server errors."""
    try:
        return await call()
    except (DomainError, ApplicationError) as error:
        raise ToolError(str(error)) from error


def build_mcp_server(propose: ProposeTask, agent: AgentReports) -> MCPServer:
    server = MCPServer(name="open-raccoon", instructions=INSTRUCTIONS)

    @server.tool()
    async def propose_task(
        title: str, description: str, source: str, source_ref: str, repository: str | None = None
    ) -> dict[str, Any]:
        """Propose a task found in a source. `source` names where it came from (for example "GitHub issues");
        `source_ref` is the link or id of the original item. Proposing the same item twice returns the
        existing task."""

        async def call() -> dict[str, Any]:
            proposal = Proposal(
                title=title,
                description=description,
                source=source,
                source_ref=source_ref,
                repository=repository,
            )
            task, created = await propose.execute(proposal, Actor.OPENCLAW)
            return {"task_id": task.display_id, "status": task.status.value, "created": created}

        return await _as_tool_result(call)

    @server.tool()
    async def get_task(task_id: str, work_token: str) -> dict[str, Any]:
        """The task you were given, the reviewer's notes, and which run this is (work or finish)."""
        return await _as_tool_result(lambda: agent.get_task(task_id, work_token))

    @server.tool()
    async def report_progress(
        task_id: str, work_token: str, note: str, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        """A short progress note. Call it at least every few minutes: silent tasks are marked stuck."""
        return await _as_tool_result(
            lambda: agent.report_progress(task_id, work_token, note, idempotency_key)
        )

    @server.tool()
    async def submit_result(
        task_id: str,
        work_token: str,
        summary: str,
        branch: str | None = None,
        links: list[str] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """The work is ready for review. Do not do the final action until a finish run tells you to."""
        return await _as_tool_result(
            lambda: agent.submit_result(task_id, work_token, summary, branch, links or [], idempotency_key)
        )

    @server.tool()
    async def report_done(
        task_id: str,
        work_token: str,
        link: str | None = None,
        note: str = "",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """The final action is done. Include its link, for example the pull request URL."""
        return await _as_tool_result(
            lambda: agent.report_done(task_id, work_token, link, note, idempotency_key)
        )

    @server.tool()
    async def report_failed(
        task_id: str, work_token: str, reason: str, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        """You cannot continue. The task waits as stuck until the user retries it."""
        return await _as_tool_result(
            lambda: agent.report_failed(task_id, work_token, reason, idempotency_key)
        )

    return server
