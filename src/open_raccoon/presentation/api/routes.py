import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from open_raccoon.application.use_cases.board_actions import BoardActions
from open_raccoon.application.use_cases.propose_task import Proposal, ProposeTask
from open_raccoon.application.use_cases.queries import TaskQueries
from open_raccoon.application.use_cases.sources import ManageSources
from open_raccoon.domain.models import ACTIVE_STATUSES, Actor
from open_raccoon.infra.system import InProcessEventPublisher
from open_raccoon.presentation.api.auth import CookieAuth
from open_raccoon.presentation.api.schemas import (
    EventOut,
    LoginIn,
    NewTaskIn,
    NoteIn,
    ReorderIn,
    SourceIn,
    SourceOut,
    StatusOut,
    TaskDetailOut,
    TaskOut,
)


@dataclass(frozen=True)
class ApiDependencies:
    auth: CookieAuth
    propose: ProposeTask
    board: BoardActions
    queries: TaskQueries
    sources: ManageSources
    publisher: InProcessEventPublisher
    status: StatusOut


def build_router(deps: ApiDependencies) -> APIRouter:
    public = APIRouter(prefix="/api")
    private = APIRouter(prefix="/api", dependencies=[Depends(deps.auth.require)])
    _add_session_routes(public, private, deps)
    _add_task_routes(private, deps)
    _add_task_action_routes(private, deps)
    _add_board_routes(private, deps)
    router = APIRouter()
    router.include_router(public)
    router.include_router(private)
    return router


def _add_session_routes(public: APIRouter, private: APIRouter, deps: ApiDependencies) -> None:
    @public.post("/session")
    async def sign_in(body: LoginIn, response: Response) -> dict[str, bool]:
        if not deps.auth.token_matches(body.token):
            response.status_code = 401
            return {"ok": False}
        deps.auth.issue(response)
        return {"ok": True}

    @public.delete("/session")
    async def sign_out(response: Response) -> dict[str, bool]:
        deps.auth.clear(response)
        return {"ok": True}

    @private.get("/session")
    async def session() -> dict[str, bool]:
        return {"ok": True}


def _add_task_routes(router: APIRouter, deps: ApiDependencies) -> None:
    @router.get("/tasks")
    async def list_tasks() -> list[TaskOut]:
        return [TaskOut.of(t) for t in await deps.queries.list_tasks()]

    @router.post("/tasks")
    async def add_task(body: NewTaskIn) -> TaskOut:
        proposal = Proposal(title=body.title, description=body.description, repository=body.repository)
        task, _ = await deps.propose.execute(proposal, Actor.YOU)
        return TaskOut.of(task)

    @router.get("/tasks/{task_id}")
    async def task_detail(task_id: str) -> TaskDetailOut:
        task, events = await deps.queries.task_with_events(task_id)
        return TaskDetailOut(task=TaskOut.of(task), events=[EventOut.of(e) for e in events])

    @router.post("/tasks/{task_id}/send-back")
    async def send_back(task_id: str, body: NoteIn) -> TaskOut:
        return TaskOut.of(await deps.board.send_back(task_id, body.note))

    @router.post("/tasks/{task_id}/reorder")
    async def reorder(task_id: str, body: ReorderIn) -> TaskOut:
        return TaskOut.of(await deps.board.reorder(task_id, body.before_id, body.after_id))


def _add_task_action_routes(router: APIRouter, deps: ApiDependencies) -> None:
    """One-click actions on a task: each maps a URL verb to a board action."""
    actions = {
        "approve": deps.board.approve,
        "reject": deps.board.reject,
        "approve-finish": deps.board.approve_finish,
        "retry": deps.board.retry,
        "cancel": deps.board.cancel,
    }

    @router.post("/tasks/{task_id}/{action}")
    async def act(task_id: str, action: str) -> TaskOut:
        if action not in actions:
            raise HTTPException(status_code=404, detail=f"Unknown action {action}")
        return TaskOut.of(await actions[action](task_id))


def _add_board_routes(router: APIRouter, deps: ApiDependencies) -> None:
    @router.get("/sources")
    async def list_sources() -> list[SourceOut]:
        return [SourceOut.of(s) for s in await deps.sources.list_all()]

    @router.put("/sources/{name}")
    async def update_source(name: str, body: SourceIn) -> SourceOut:
        updated = await deps.sources.update(name, body.approve_start, body.approve_finish, body.final_action)
        return SourceOut.of(updated)

    @router.get("/status")
    async def status() -> StatusOut:
        tasks = await deps.queries.list_tasks()
        used = sum(1 for t in tasks if t.status in ACTIVE_STATUSES)
        return deps.status.model_copy(update={"slots_used": used})

    @router.get("/stream")
    async def stream(request: Request) -> StreamingResponse:
        return StreamingResponse(
            _events(request, deps.publisher),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )


async def _events(request: Request, publisher: InProcessEventPublisher) -> AsyncIterator[str]:
    queue = publisher.subscribe()
    try:
        yield ": connected\n\n"
        while not await request.is_disconnected():
            yield await _next_message(queue)
    finally:
        publisher.unsubscribe(queue)


async def _next_message(queue: asyncio.Queue[str]) -> str:
    try:
        task_id = await asyncio.wait_for(queue.get(), timeout=20)
    except TimeoutError:
        return ": ping\n\n"
    return f"event: task\ndata: {task_id}\n\n"
