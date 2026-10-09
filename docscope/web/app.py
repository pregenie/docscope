"""Serve the same offline application at library and document routes."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount_web_ui(app: FastAPI) -> None:
    static_dir = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", include_in_schema=False)
    @app.get("/documents/{document_id}", include_in_schema=False)
    def reader(document_id: str | None = None):
        return FileResponse(static_dir / "index.html")


def create_web_app() -> FastAPI:
    from ..api.app import create_app

    return create_app()
