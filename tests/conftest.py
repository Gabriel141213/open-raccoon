import os
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from testcontainers.community.postgres import PostgresContainer

# Tests never read the developer's .env.
for name in ["DATABASE_URL", "ADMIN_TOKEN", "MCP_TOKEN", "OPENCLAW_HOOK_URL", "OPENCLAW_HOOK_TOKEN"]:
    os.environ.pop(name, None)

from open_raccoon.application.use_cases.agent_reports import AgentReports  # noqa: E402
from open_raccoon.application.use_cases.board_actions import BoardActions  # noqa: E402
from open_raccoon.application.use_cases.dispatcher import Dispatcher  # noqa: E402
from open_raccoon.application.use_cases.propose_task import ProposeTask  # noqa: E402
from open_raccoon.application.use_cases.queries import TaskQueries  # noqa: E402
from open_raccoon.application.use_cases.run_starter import RunStarter  # noqa: E402
from open_raccoon.application.use_cases.sources import ManageSources  # noqa: E402
from open_raccoon.infra.persistence.database import create_engine, migrate  # noqa: E402
from open_raccoon.infra.persistence.source_repository import SqlSourceRepository  # noqa: E402
from open_raccoon.infra.persistence.task_repository import SqlTaskRepository  # noqa: E402
from tests.fakes import FakeClock, FakeOpenClaw, RecordingPublisher, SequentialTokens  # noqa: E402

POSTGRES_IMAGE = "pgvector/pgvector:pg16"


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as container:
        yield container.get_connection_url()


@pytest.fixture(scope="session")
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(database_url)
    await migrate(engine)
    yield engine
    await engine.dispose()


@pytest.fixture
async def clean_engine(engine: AsyncEngine) -> AsyncEngine:
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE tasks, sources RESTART IDENTITY CASCADE"))
    return engine


@dataclass
class World:
    """Every use case wired to a real database and fake OpenClaw, clock and tokens."""

    clock: FakeClock
    openclaw: FakeOpenClaw
    published: RecordingPublisher
    propose: ProposeTask
    board: BoardActions
    dispatcher: Dispatcher
    agent: AgentReports
    sources: ManageSources
    queries: TaskQueries


def build_world(engine: AsyncEngine, max_parallel: int = 1) -> World:
    tasks, sources = SqlTaskRepository(engine), SqlSourceRepository(engine)
    clock, openclaw, published = FakeClock(), FakeOpenClaw(), RecordingPublisher()
    runs = RunStarter(tasks, sources, openclaw, SequentialTokens(), clock, published, stuck_after_minutes=20)
    return World(
        clock=clock,
        openclaw=openclaw,
        published=published,
        propose=ProposeTask(tasks, sources, clock, published),
        board=BoardActions(tasks, runs, clock, published),
        dispatcher=Dispatcher(tasks, runs, clock, published, max_parallel, timedelta(minutes=20)),
        agent=AgentReports(tasks, sources, runs, clock, published),
        sources=ManageSources(sources),
        queries=TaskQueries(tasks),
    )


@pytest.fixture
async def world(clean_engine: AsyncEngine) -> World:
    return build_world(clean_engine)
