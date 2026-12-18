from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse


def mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serves the built frontend; unknown paths get index.html so the app can route them."""
    index = dist / "index.html"
    if not index.exists():
        return
    # The build is fixed while the server runs, so the file list is read once.
    files = {str(path.relative_to(dist)): path for path in dist.rglob("*") if path.is_file()}

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> FileResponse:
        if path.startswith(("api/", "mcp")):
            raise HTTPException(status_code=404)
        if path in files:
            return FileResponse(files[path])
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
