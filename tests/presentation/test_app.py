import asyncio
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine

from open_raccoon.infra.config.settings import Settings
from open_raccoon.main.composer.container import build_app
from tests.fakes import FakeClock, FakeOpenClaw, SequentialTokens

pytestmark = pytest.mark.postgres

ADMIN = "admin-token-0123456789"
MCP = "mcp-token-0123456789ab"


@pytest.fixture
async def app_and_openclaw(
    clean_engine: AsyncEngine, database_url: str
) -> AsyncIterator[tuple[FastAPI, FakeOpenClaw]]:
    settings = Settings(
        _env_file=None,
        database_url=database_url,
        admin_token=ADMIN,
        mcp_token=MCP,
        openclaw_hook_url="http://openclaw.test/hooks/agent",
        openclaw_hook_token="hook-token-123",
        frontend_dist="/nonexistent",
    )
    openclaw = FakeOpenClaw()
    app = build_app(
        settings, openclaw=openclaw, clock=FakeClock(), tokens=SequentialTokens(), run_dispatcher=False
    )
    # The MCP session manager must be closed by the task that opened it, so the lifespan gets its own task.
    started, stop = asyncio.Event(), asyncio.Event()

    async def serve() -> None:
        async with app.router.lifespan_context(app):
            started.set()
            await stop.wait()

    server = asyncio.create_task(serve())
    await started.wait()
    yield app, openclaw
    stop.set()
    await server


@pytest.fixture
async def client(app_and_openclaw: tuple[FastAPI, FakeOpenClaw]) -> AsyncIterator[httpx.AsyncClient]:
    app, _ = app_and_openclaw
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://raccoon.test") as http:
        yield http


async def mcp_call(
    http: httpx.AsyncClient, tool: str, arguments: dict[str, Any], token: str = MCP
) -> httpx.Response:
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"}
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool, "arguments": arguments},
    }
    return await http.post("/mcp/", json=body, headers=headers)


def tool_result(response: httpx.Response) -> tuple[bool, dict[str, Any] | str]:
    result = response.json()["result"]
    if result.get("isError"):
        return True, result["content"][0]["text"]
    return False, result.get("structuredContent") or result


async def signed_in(http: httpx.AsyncClient) -> httpx.AsyncClient:
    assert (await http.post("/api/session", json={"token": ADMIN})).status_code == 200
    return http


async def test_the_board_needs_a_session(client: httpx.AsyncClient):
    assert (await client.get("/api/tasks")).status_code == 401
    assert (await client.post("/api/session", json={"token": "wrong"})).status_code == 401
    response = await client.post("/api/session", json={"token": ADMIN})
    assert "httponly" in response.headers["set-cookie"].lower()
    assert (await client.get("/api/tasks")).status_code == 200


async def test_mcp_refuses_a_missing_or_wrong_token(client: httpx.AsyncClient):
    response = await mcp_call(client, "propose_task", {}, token="wrong-token-wrong-token")
    assert response.status_code == 401


async def test_mcp_answers_with_and_without_the_trailing_slash(client: httpx.AsyncClient):
    headers = {"Authorization": f"Bearer {MCP}", "Accept": "application/json, text/event-stream"}
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    for url in ["/mcp", "/mcp/"]:
        response = await client.post(url, json=body, headers=headers)
        names = {tool["name"] for tool in response.json()["result"]["tools"]}
        assert "propose_task" in names and "report_done" in names, url


async def test_openclaw_and_the_user_complete_a_task_through_mcp_and_the_api(
    client: httpx.AsyncClient, app_and_openclaw: tuple[FastAPI, FakeOpenClaw]
):
    app, openclaw = app_and_openclaw
    proposal = {
        "title": "Fix the login button",
        "description": "Tap does nothing",
        "source": "GitHub issues",
        "source_ref": "https://github.com/o/r/issues/1",
        "repository": "o/r",
    }
    error, proposed = tool_result(await mcp_call(client, "propose_task", proposal))
    assert not error and proposed == {"task_id": "T-1", "status": "backlog", "created": True}

    http = await signed_in(client)
    assert (await http.post("/api/tasks/T-1/approve")).json()["status"] == "stack"
    await app.state.dispatcher.tick()
    assert openclaw.last.session_key == "raccoon:T-1"
    token = openclaw.token_for("raccoon:T-1")

    error, message = tool_result(
        await mcp_call(client, "submit_result", {"task_id": "T-1", "work_token": "wt_bad", "summary": "x"})
    )
    assert error and "not valid for T-1" in str(message)

    error, _ = tool_result(
        await mcp_call(
            client,
            "submit_result",
            {"task_id": "T-1", "work_token": token, "summary": "Fixed", "branch": "raccoon/t1"},
        )
    )
    assert not error
    assert (await http.post("/api/tasks/T-1/approve-finish")).json()["status"] == "finishing"
    finish_token = openclaw.token_for("raccoon:T-1")
    error, done = tool_result(
        await mcp_call(
            client,
            "report_done",
            {"task_id": "T-1", "work_token": finish_token, "link": "https://github.com/o/r/pull/2"},
        )
    )
    assert not error and done["status"] == "done"

    detail = (await http.get("/api/tasks/T-1")).json()
    assert detail["task"]["final_link"] == "https://github.com/o/r/pull/2"
    kinds = [e["kind"] for e in detail["events"]]
    assert "refused_update" in kinds and kinds[-1] == "done"


async def test_the_user_changes_a_sources_rules(client: httpx.AsyncClient):
    await mcp_call(
        client,
        "propose_task",
        {"title": "A task", "description": "", "source": "Slack", "source_ref": "msg-1"},
    )
    http = await signed_in(client)
    body = {"approve_start": False, "approve_finish": True, "final_action": "write_report"}
    assert (await http.put("/api/sources/Slack", json=body)).status_code == 200
    sources = (await http.get("/api/sources")).json()
    assert sources == [{"name": "Slack", **body}]


async def test_an_illegal_board_action_is_a_conflict(client: httpx.AsyncClient):
    http = await signed_in(client)
    task = (await http.post("/api/tasks", json={"title": "Manual task"})).json()
    assert task["status"] == "stack"
    response = await http.post(f"/api/tasks/{task['id']}/approve-finish")
    assert response.status_code == 409
    assert (await http.get("/api/tasks/T-99")).status_code == 404
