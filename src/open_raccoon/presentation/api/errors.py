from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from open_raccoon.application.exceptions import ConcurrentChange, TaskNotFound
from open_raccoon.domain.exceptions import DomainError


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(TaskNotFound)
    async def not_found(_: Request, error: TaskNotFound) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(DomainError)
    async def refused(_: Request, error: DomainError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(ConcurrentChange)
    async def changed(_: Request, error: ConcurrentChange) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)
