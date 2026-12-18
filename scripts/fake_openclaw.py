"""A stand-in for the OpenClaw Gateway, for local development only.

It accepts POST /hooks/agent like the real webhook, then plays the agent through Open Raccoon's MCP tools:
a work run reports progress and submits a result; a finish run reports done with a made-up link.
`python scripts/fake_openclaw.py propose "Title"` proposes a task the way the intake job would.
"""

import asyncio
import os
import re
import sys
from typing import Any

import httpx
import uvicorn
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException

MCP_URL = os.environ.get("RACCOON_MCP_URL", "http://127.0.0.1:8000/mcp/")
MCP_TOKEN = os.environ["MCP_TOKEN"]
HOOK_TOKEN = os.environ["OPENCLAW_HOOK_TOKEN"]
DELAY_SECONDS = float(os.environ.get("FAKE_DELAY_SECONDS", "2"))

app = FastAPI()


async def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    headers = {"Authorization": f"Bearer {MCP_TOKEN}", "Accept": "application/json, text/event-stream"}
    async with httpx.AsyncClient() as http:
        response = await http.post(MCP_URL, json=body, headers=headers, timeout=30)
    result = response.json()["result"]
    print(
        f"[fake-openclaw] {name} -> {result.get('structuredContent') or result['content'][0]['text']}",
        flush=True,
    )
    return result


async def play(message: str) -> None:
    task_id = re.search(r'task_id "([^"]+)"', message)
    token = re.search(r'work_token "([^"]+)"', message)
    if not task_id or not token:
        return
    ids = {"task_id": task_id.group(1), "work_token": token.group(1)}
    await asyncio.sleep(DELAY_SECONDS)
    if "Do the final action now" in message:
        number = ids["task_id"].removeprefix("T-")
        await call_tool("report_done", {**ids, "link": f"https://example.invalid/pull/{number}"})
        return
    await call_tool("report_progress", {**ids, "note": "Reading the code"})
    await asyncio.sleep(DELAY_SECONDS)
    await call_tool(
        "submit_result",
        {**ids, "summary": "Made the change (fake agent).", "branch": f"raccoon/{ids['task_id'].lower()}"},
    )


@app.post("/hooks/agent")
async def hook(
    payload: dict[str, Any], background: BackgroundTasks, authorization: str = Header("")
) -> dict[str, Any]:
    if authorization != f"Bearer {HOOK_TOKEN}":
        raise HTTPException(status_code=401)
    if not str(payload.get("sessionKey", "")).startswith("raccoon:"):
        raise HTTPException(status_code=400, detail="session key not allowed")
    print(f"[fake-openclaw] run for {payload['sessionKey']}", flush=True)
    background.add_task(play, payload["message"])
    return {"ok": True, "runId": "fake"}


if __name__ == "__main__":
    if sys.argv[1:2] == ["propose"]:
        title = sys.argv[2]
        ref = sys.argv[3] if len(sys.argv) > 3 else title
        asyncio.run(
            call_tool(
                "propose_task",
                {
                    "title": title,
                    "description": "Found by the fake intake.",
                    "source": "Fake intake",
                    "source_ref": ref,
                    "repository": "demo/repo",
                },
            )
        )
    else:
        uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("FAKE_OPENCLAW_PORT", "18789")))
