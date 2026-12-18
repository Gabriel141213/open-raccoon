import asyncio
import contextlib
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path

import httpx
import structlog
from fastapi import FastAPI
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import Mount, Route

from open_raccoon.application.interfaces import IClock, IOpenClawClient, ITokenGenerator
from open_raccoon.application.use_cases.agent_reports import AgentReports
from open_raccoon.application.use_cases.board_actions import BoardActions
from open_raccoon.application.use_cases.dispatcher import Dispatcher
from open_raccoon.application.use_cases.propose_task import ProposeTask
from open_raccoon.application.use_cases.queries import TaskQueries
from open_raccoon.application.use_cases.run_starter import RunStarter
from open_raccoon.application.use_cases.sources import ManageSources
from open_raccoon.infra.api.openclaw.client import HttpOpenClawClient
from open_raccoon.infra.config.settings import Settings
from open_raccoon.infra.persistence.database import create_engine, migrate
from open_raccoon.infra.persistence.source_repository import SqlSourceRepository
from open_raccoon.infra.persistence.task_repository import SqlTaskRepository
from open_raccoon.infra.system import InProcessEventPublisher, SecretTokenGenerator, SystemClock
from open_raccoon.presentation.api.auth import CookieAuth
from open_raccoon.presentation.api.errors import install_error_handlers
from open_raccoon.presentation.api.routes import ApiDependencies, build_router
from open_raccoon.presentation.api.schemas import StatusOut
from open_raccoon.presentation.mcp.auth import BearerTokenGate, ExactPath
from open_raccoon.presentation.mcp.server import build_mcp_server
from open_raccoon.presentation.web import mount_frontend

log = structlog.get_logger()


async def _run_dispatcher(dispatcher: Dispatcher, every_seconds: float) -> None:
    while True:
        try:
            await dispatcher.tick()
        except Exception:  # A failed tick must not stop the loop; the next one tries again.
            log.exception("dispatcher_tick_failed")
        await asyncio.sleep(every_seconds)


def build_app(
    settings: Settings,
    *,
    openclaw: IOpenClawClient | None = None,
    clock: IClock | None = None,
    tokens: ITokenGenerator | None = None,
    run_dispatcher: bool = True,
) -> FastAPI:
    """The only place that creates concrete adapters. Tests pass fakes for the external ones."""
    engine = create_engine(settings.database_url)
    tasks, sources = SqlTaskRepository(engine), SqlSourceRepository(engine)
    clock = clock or SystemClock()
    publisher = InProcessEventPublisher()
    http = httpx.AsyncClient()
    openclaw = openclaw or HttpOpenClawClient(
        settings.openclaw_hook_url,
        settings.openclaw_hook_token.get_secret_value(),
        settings.openclaw_agent_id,
        http,
    )
    runs = RunStarter(
        tasks,
        sources,
        openclaw,
        tokens or SecretTokenGenerator(),
        clock,
        publisher,
        settings.stuck_after_minutes,
    )
    propose = ProposeTask(tasks, sources, clock, publisher)
    agent = AgentReports(tasks, sources, runs, clock, publisher)
    dispatcher = Dispatcher(
        tasks, runs, clock, publisher, settings.max_parallel, timedelta(minutes=settings.stuck_after_minutes)
    )

    mcp = build_mcp_server(propose, agent)
    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        # The bearer token protects /mcp; Host checks would break access through a container name.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await migrate(engine)
        loop = (
            asyncio.create_task(_run_dispatcher(dispatcher, settings.tick_seconds))
            if run_dispatcher
            else None
        )
        async with mcp.session_manager.run():
            yield
        if loop:
            loop.cancel()
        await http.aclose()
        await engine.dispose()

    app = FastAPI(title="Open Raccoon", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.dispatcher = dispatcher
    install_error_handlers(app)
    status = StatusOut(
        slots_used=0,
        slots_max=settings.max_parallel,
        stuck_after_minutes=settings.stuck_after_minutes,
        openclaw_hook_url=settings.openclaw_hook_url,
        openclaw_agent_id=settings.openclaw_agent_id,
        mcp_url=f"{settings.public_url.rstrip('/')}/mcp",
    )
    deps = ApiDependencies(
        auth=CookieAuth(settings.admin_token.get_secret_value(), settings.cookie_secure),
        propose=propose,
        board=BoardActions(tasks, runs, clock, publisher),
        queries=TaskQueries(tasks),
        sources=ManageSources(sources),
        publisher=publisher,
        status=status,
    )
    app.include_router(build_router(deps))
    gated_mcp = BearerTokenGate(mcp_app, settings.mcp_token.get_secret_value())
    app.router.routes.append(Route("/mcp", endpoint=ExactPath(gated_mcp)))
    app.router.routes.append(Mount("/mcp", app=gated_mcp))
    mount_frontend(app, Path(settings.frontend_dist))
    return app
