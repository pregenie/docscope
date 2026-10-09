"""Local lifecycle and recovery operations."""

import platform
import secrets
import subprocess
import sys
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ...runtime.files import DocumentError
from ..dependencies import get_runtime

router = APIRouter()


class BrowserPreferences(BaseModel):
    source_id: str = Field("", max_length=64)
    path: str = Field("", max_length=4096)
    query: str = Field("", max_length=500)
    search_mode: Literal["content", "filename"] = "content"
    sort_by: Literal[
        "-modified_at", "modified_at", "filename", "-filename", "format", "relevance"
    ] = "-modified_at"
    format: str = Field("", max_length=32)


@router.get("/api/v1/preferences/browser")
def browser_preferences(request: Request):
    return get_runtime(request).state.get("preferences", "browser")


@router.put("/api/v1/preferences/browser")
def save_browser_preferences(body: BrowserPreferences, request: Request):
    runtime = get_runtime(request)
    if body.source_id:
        runtime.documents.source(body.source_id)
    value = body.model_dump()
    runtime.state.put("preferences", "browser", value)
    return value


@router.post("/api/local-launch")
def local_launch(request: Request):
    session = request.app.state.session
    import time

    with session.lock:
        session.bootstrap = secrets.token_urlsafe(32)
        session.bootstrap_used = False
        session.created = time.monotonic()
    return {"bootstrap": session.bootstrap}


class SourceUpdate(BaseModel):
    watch: bool = False
    exclusions: list[str] | None = Field(None, max_length=100)


@router.patch("/api/v1/sources/{source_id}")
def update_source(source_id: str, body: SourceUpdate, request: Request):
    runtime = get_runtime(request)
    source = runtime.documents.source(source_id)
    source["watch"] = body.watch
    if body.exclusions is not None:
        source["exclusions"] = body.exclusions
    runtime.state.put("sources", source_id, source)
    runtime.watcher.refresh()
    return source


@router.post("/api/v1/source-picker")
def pick_source():
    if sys.platform == "darwin":
        command = [
            "osascript",
            "-e",
            'POSIX path of (choose folder with prompt "Choose a DocScope document folder")',
        ]
    elif sys.platform == "win32":
        script = 'Add-Type -AssemblyName System.Windows.Forms; $d=New-Object System.Windows.Forms.FolderBrowserDialog; if($d.ShowDialog() -eq "OK") { $d.SelectedPath }'
        command = ["powershell", "-NoProfile", "-STA", "-Command", script]
    else:
        import shutil

        if shutil.which("zenity"):
            command = [
                "zenity",
                "--file-selection",
                "--directory",
                "--title=Choose a DocScope document folder",
            ]
        elif shutil.which("kdialog"):
            command = ["kdialog", "--getexistingdirectory"]
        else:
            raise DocumentError(
                "picker_unavailable", "Paste a folder path into the field to add it.", 422
            )
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    except subprocess.TimeoutExpired as exc:
        raise DocumentError("picker_cancelled", "Folder selection timed out.", 408) from exc
    return {"path": result.stdout.strip() if result.returncode == 0 else ""}


@router.post("/api/v1/backups", status_code=201)
def create_backup(request: Request):
    from ...runtime.management import backup

    return backup(get_runtime(request))


@router.get("/api/v1/diagnostics")
def diagnostics(request: Request):
    runtime = get_runtime(request)
    from ...rendering.office import converter_path

    return JSONResponse(
        {
            "version": "1.0.0",
            "system": platform.system(),
            "architecture": platform.machine(),
            "documents": runtime.storage.count_documents(),
            "office_converter": bool(converter_path()),
            "jobs": [
                {key: job.get(key) for key in ["state", "processed", "failed", "indexed"]}
                for job in runtime.state.list("jobs")
            ],
        },
        headers={"Content-Disposition": 'attachment; filename="docscope-diagnostics.json"'},
    )


@router.post("/api/v1/quit")
def quit_app(request: Request):
    shutdown = getattr(request.app.state, "shutdown", None)
    if shutdown:
        import threading

        threading.Timer(0.3, shutdown).start()
    return {"stopping": bool(shutdown)}
