import uvicorn

from open_raccoon.infra.config.settings import Settings
from open_raccoon.main.composer.container import build_app
from open_raccoon.observability.logging import configure_logging


def run() -> None:
    configure_logging()
    settings = Settings()  # type: ignore[call-arg]  # values come from the environment
    uvicorn.run(
        build_app(settings), host=settings.host, port=settings.port, log_config=None, proxy_headers=False
    )
