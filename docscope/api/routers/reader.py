"""Local-session API for the reader, source grants, jobs and Markdown editor."""

import mimetypes
import secrets
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from fastapi import APIRouter, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ...rendering.formats import capabilities, detect
from ...runtime.files import DocumentError, atomic_write, read_source, revision, within_root
from ..dependencies import get_runtime

router = APIRouter()


class SessionBody(BaseModel):
    token: str = Field(max_length=200)


class SelectionBody(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


class SourceBody(BaseModel):
    selection_id: str


class ScanBody(BaseModel):
    source_id: str
    formats: list[str] | None = None


class DraftBody(BaseModel):
    content: str = Field(max_length=10 * 1024 * 1024)
    base_revision: str = Field(max_length=100)


class SaveBody(BaseModel):
    content: str = Field(max_length=10 * 1024 * 1024)
    editor_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9]+$")


class SaveAsBody(SaveBody):
    source_id: str
    name: str = Field(min_length=1, max_length=255)


@router.post("/api/session")
def bootstrap(body: SessionBody, request: Request):
    if not request.app.state.session.exchange(body.token):
        raise DocumentError(
            "session_expired", "Launch DocScope again to connect this browser.", 401
        )
    response = JSONResponse({"csrf_token": request.app.state.session.csrf})
    response.set_cookie(
        request.app.state.session.cookie_name,
        request.app.state.session.token,
        httponly=True,
        samesite="strict",
        path="/",
    )
    return response


@router.get("/api/session")
def session(request: Request):
    return {"csrf_token": request.app.state.session.csrf}


@router.get("/api/v1/capabilities")
def get_capabilities():
    return {"formats": capabilities(), "version": 1}


@router.post("/api/v1/source-selections")
def select_source(body: SelectionBody, request: Request):
    path = Path(body.path).expanduser()
    if not path.is_dir():
        raise DocumentError("invalid_source", "This folder does not exist or cannot be read.", 422)
    selection_id = secrets.token_urlsafe(24)
    if not hasattr(request.app.state, "selections"):
        request.app.state.selections = {}
    request.app.state.selections[selection_id] = (str(path.resolve()), time.monotonic())
    return {"selection_id": selection_id, "path": str(path.resolve()), "name": path.name}


@router.post("/api/v1/sources", status_code=201)
def register_source(body: SourceBody, request: Request):
    choice = getattr(request.app.state, "selections", {}).pop(body.selection_id, None)
    if choice is None or time.monotonic() - choice[1] > 120:
        raise DocumentError("selection_expired", "Select and confirm the folder again.", 403)
    return get_runtime(request).documents.add_source(choice[0])


@router.get("/api/v1/sources")
def list_sources(request: Request):
    return {"items": get_runtime(request).state.list("sources")}


@router.delete("/api/v1/sources/{source_id}", status_code=204)
def remove_source(source_id: str, request: Request):
    runtime = get_runtime(request)
    runtime.documents.source(source_id)
    for job in runtime.state.list("jobs"):
        if job.get("source_id") == source_id and job["state"] in {"queued", "processing"}:
            runtime.documents.cancel(job["id"])
    runtime.state.delete("sources", source_id)
    runtime.watcher.refresh()


@router.post("/api/v1/scans", status_code=202)
def scan(body: ScanBody, request: Request):
    return get_runtime(request).documents.start_scan(body.source_id, body.formats)


@router.get("/api/v1/jobs")
def jobs(request: Request):
    return {"items": get_runtime(request).state.list("jobs")}


@router.get("/api/v1/jobs/{job_id}")
def job(job_id: str, request: Request):
    result = get_runtime(request).state.get("jobs", job_id)
    if result is None:
        raise DocumentError("missing_job", "This scan does not exist.", 404)
    return result


@router.post("/api/v1/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request):
    return get_runtime(request).documents.cancel(job_id)


@router.get("/api/v1/documents/{document_id}/preview")
def preview(
    document_id: str,
    request: Request,
    revision: str | None = None,
    sheet: int = Query(0, ge=0),
    offset: int = Query(0, ge=0),
):
    return get_runtime(request).documents.preview(document_id, revision, sheet, offset)


@router.get("/api/v1/documents/{document_id}/source")
def source_text(document_id: str, request: Request):
    result = get_runtime(request).documents.source_text(document_id)
    return JSONResponse(result, headers={"ETag": f'"{result["revision"]}"'})


@router.put("/api/v1/documents/{document_id}/source")
def save_source(
    document_id: str, body: SaveBody, request: Request, if_match: str | None = Header(None)
):
    result = get_runtime(request).documents.save(
        document_id, body.content, if_match, body.editor_id
    )
    return JSONResponse(result, headers={"ETag": f'"{result["revision"]}"'})


@router.post("/api/v1/documents/{document_id}/save-as", status_code=201)
def save_as(document_id: str, body: SaveAsBody, request: Request):
    runtime = get_runtime(request)
    runtime.documents.source_text(document_id)
    source = runtime.documents.source(body.source_id)
    if (
        Path(body.name).name != body.name
        or not detect(Path(body.name))
        or not detect(Path(body.name)).editable
    ):
        raise DocumentError(
            "invalid_name", "Choose a Markdown filename without folder separators.", 422
        )
    path = within_root(Path(source["path"]), body.name)
    with runtime.lock:
        if path.exists():
            raise DocumentError(
                "destination_exists", "This file exists. Choose a different filename.", 409
            )
        atomic_write(path, body.content.encode("utf-8"), exclusive=True)
        doc = runtime.documents.ingest(path, source)
    return {"document_id": doc.id, "revision": doc.content_hash, "path": doc.path}


@router.get("/api/v1/documents/{document_id}/drafts")
def drafts(document_id: str, request: Request):
    runtime = get_runtime(request)
    return {
        "items": [
            item for item in runtime.state.list("drafts") if item["document_id"] == document_id
        ]
    }


@router.put("/api/v1/documents/{document_id}/drafts/{editor_id}")
def save_draft(document_id: str, editor_id: str, body: DraftBody, request: Request):
    return get_runtime(request).documents.draft(
        document_id, editor_id, body.content, body.base_revision
    )


@router.delete("/api/v1/documents/{document_id}/drafts/{editor_id}", status_code=204)
def discard_draft(
    document_id: str, editor_id: str, request: Request, x_draft_updated: str | None = Header(None)
):
    runtime = get_runtime(request)
    with runtime.lock:
        key = f"{document_id}:{editor_id}"
        draft = runtime.state.get("drafts", key)
        if x_draft_updated and draft and draft["updated_at"] != x_draft_updated:
            raise DocumentError(
                "draft_changed", "This draft has newer changes and was retained.", 409
            )
        runtime.state.delete("drafts", key)


def byte_response(data: bytes, name: str, request: Request, download: bool = False):
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    # HTML/SVG originals are downloads; only isolated/sanitized previews execute in the reader.
    if mime in {"text/html", "image/svg+xml"}:
        download = True
    headers = {"Accept-Ranges": "bytes", "ETag": f'"{revision(data)}"'}
    if download:
        headers["Content-Disposition"] = "attachment; filename*=UTF-8''" + quote(name)
    requested = request.headers.get("range")
    if requested and not download:
        import re

        match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested)
        if not match:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{len(data)}"})
        start = int(match[1]) if match[1] else max(0, len(data) - int(match[2] or 0))
        end = min(int(match[2]) if match[1] and match[2] else len(data) - 1, len(data) - 1)
        if start > end or start >= len(data):
            return Response(status_code=416, headers={"Content-Range": f"bytes */{len(data)}"})
        headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
        return Response(data[start : end + 1], status_code=206, media_type=mime, headers=headers)
    return Response(data, media_type=mime, headers=headers)


@router.get("/api/v1/documents/{document_id}/original")
def original(
    document_id: str, request: Request, revision: str | None = None, download: bool = False
):
    _, path, data = get_runtime(request).documents.read(document_id, revision)
    return byte_response(data, path.name, request, download)


@router.get("/api/v1/documents/{document_id}/resolve")
def resolve_link(document_id: str, request: Request, href: str = Query(max_length=4096)):
    runtime = get_runtime(request)
    doc, path = runtime.documents.resolve(document_id)
    url = urlsplit(href)
    if url.scheme or url.netloc or "\\" in href:
        raise DocumentError(
            "external_resource", "External resources are not loaded automatically.", 403
        )
    source = runtime.documents.source(doc.metadata.get("source_id", ""))
    root = Path(source["path"])
    relative = unquote(url.path)
    target = (
        root / relative.lstrip("/") if relative.startswith("/") else path.parent / relative
    ).resolve()
    if not target.is_relative_to(root):
        raise DocumentError("forbidden_path", "The link leaves the selected source folder.", 403)
    checked = within_root(root, target.relative_to(root).as_posix())
    if not checked.is_file():
        raise DocumentError("missing", "The linked file cannot be found.", 404)
    spec = detect(checked)
    if spec and spec.renderer == "image":
        from hashlib import sha256

        asset_id = sha256((document_id + source["id"] + str(target)).encode()).hexdigest()
        runtime.state.put(
            "assets",
            asset_id,
            {
                "document_id": document_id,
                "source_id": source["id"],
                "relative_path": target.relative_to(root).as_posix(),
            },
        )
        return {"kind": "image", "url": f"/api/v1/documents/{document_id}/assets/{asset_id}"}
    target_doc = runtime.documents.ingest(checked, source)
    return {"kind": "document", "document_id": target_doc.id, "fragment": url.fragment}


@router.get("/api/v1/documents/{document_id}/assets/{asset_id}")
def asset(document_id: str, asset_id: str, request: Request):
    runtime = get_runtime(request)
    grant = runtime.state.get("assets", asset_id)
    if not grant or grant["document_id"] != document_id:
        raise DocumentError("missing_asset", "This image is not part of this document.", 404)
    source = runtime.documents.source(grant["source_id"])
    path = within_root(Path(source["path"]), grant["relative_path"])
    if path.suffix.lower() == ".svg":
        from ...rendering.svg import sanitize_svg

        return Response(sanitize_svg(read_source(path)), media_type="image/svg+xml")
    return byte_response(read_source(path), path.name, request)


@router.get("/api/v1/documents/{document_id}/image")
def image_preview(
    document_id: str,
    request: Request,
    page: int = Query(0, ge=0, le=199),
    revision: str | None = None,
):
    from PIL import Image, ImageOps

    _, path, data = get_runtime(request).documents.read(document_id, revision)
    spec = detect(path)
    if not spec or spec.renderer != "image":
        raise DocumentError("unsupported", "This file is not an image.", 415)
    if path.suffix.lower() == ".svg":
        from ...rendering.svg import sanitize_svg

        return Response(sanitize_svg(data), media_type="image/svg+xml")
    if path.suffix.lower() in {".gif", ".webp"}:
        return byte_response(data, path.name, request)
    with Image.open(BytesIO(data)) as image:
        if image.width * image.height > 100_000_000:
            raise DocumentError("too_large", "This image exceeds the pixel limit.", 413)
        if page >= getattr(image, "n_frames", 1):
            raise DocumentError("invalid_page", "This image page does not exist.", 404)
        image.seek(page)
        display = ImageOps.exif_transpose(image).convert("RGBA")
        buffer = BytesIO()
        display.save(buffer, format="PNG")
        return Response(buffer.getvalue(), media_type="image/png")


@router.api_route("/api/v1/documents/{document_id}/rendition", methods=["GET", "HEAD"])
def office_rendition(document_id: str, request: Request, revision: str | None = None):
    from ...rendering.office import convert

    runtime = get_runtime(request)
    doc, path, data = runtime.documents.read(document_id, revision)
    if not detect(path) or detect(path).renderer not in {"office", "spreadsheet"}:
        raise DocumentError("unsupported", "This document does not require Office conversion.", 415)
    try:
        output = convert(data, path.suffix.lower(), runtime.profile)
        runtime.documents.read(document_id, revision or doc.content_hash)
        doc.metadata.update(preview_state="ready", preview_revision=doc.content_hash)
        runtime.storage.store_document(doc)
        return byte_response(read_source(output), "preview.pdf", request)
    except DocumentError as exc:
        doc.metadata.update(preview_state="failed", preview_error=str(exc))
        runtime.storage.store_document(doc)
        raise


@router.get("/api/v1/sources/{source_id}/entries")
def folder_entries(
    source_id: str,
    request: Request,
    path: str = "",
    q: str = Query("", max_length=200),
    sort_by: str = Query(
        "-modified_at", pattern="^(-?modified_at|-?filename|title|format|relevance)$"
    ),
    format: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
):
    """Browse immediately, without waiting for a scan or creating catalog records."""
    runtime = get_runtime(request)
    source = runtime.documents.source(source_id)
    root = Path(source["path"])
    folder = within_root(root, path)
    if not folder.is_dir():
        raise DocumentError("missing_folder", "This folder is unavailable.", 404)
    import fnmatch
    import os

    entries = []

    def consider(child):
        if any(fnmatch.fnmatch(child.name, rule) for rule in source["exclusions"]):
            return
        if q and q.casefold() not in child.name.casefold():
            return
        try:
            if child.is_symlink() or (hasattr(child, "is_junction") and child.is_junction()):
                return
            info = child.stat()
            directory = child.is_dir()
            spec = detect(child)
            if format and not directory and (spec is None or spec.format.value != format):
                return
            entries.append(
                {
                    "name": child.name,
                    "path": child.relative_to(root).as_posix(),
                    "directory": directory,
                    "size": info.st_size,
                    "format": spec.label if spec else "Other file",
                    "preview_supported": bool(spec),
                    "modified_at": info.st_mtime,
                }
            )
        except OSError:
            return

    if q:
        # Filename search spans this folder's descendants without a content index.
        for directory, folders, names in os.walk(folder, followlinks=False):
            folders[:] = [
                name
                for name in folders
                if not any(fnmatch.fnmatch(name, rule) for rule in source["exclusions"])
                and not (Path(directory) / name).is_symlink()
            ]
            for name in folders + names:
                consider(Path(directory) / name)
            if len(entries) > 50000:
                raise DocumentError(
                    "too_many_results", "Narrow the filename search or choose a subfolder.", 422
                )
    else:
        for child in folder.iterdir():
            consider(child)
    # Apply the chosen order before pagination, with folders kept together first.
    entries.sort(key=lambda item: (item["name"].casefold(), item["path"]))
    field = sort_by.lstrip("-")
    if field == "modified_at":
        entries.sort(key=lambda item: item["modified_at"], reverse=sort_by.startswith("-"))
    elif field == "format":
        entries.sort(key=lambda item: item["format"].casefold())
    elif sort_by == "-filename":
        entries.reverse()
    entries.sort(key=lambda item: not item["directory"])
    return {
        "source_id": source_id,
        "path": path,
        "items": entries[offset : offset + limit],
        "total": len(entries),
        "offset": offset,
    }


class OpenEntryBody(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


@router.post("/api/v1/sources/{source_id}/open")
def open_entry(source_id: str, body: OpenEntryBody, request: Request):
    runtime = get_runtime(request)
    source = runtime.documents.source(source_id)
    path = within_root(Path(source["path"]), body.path)
    doc = runtime.documents.ingest(path, source)
    return {"document_id": doc.id}


@router.get("/api/v1/sources/{source_id}/download")
def download_entry(source_id: str, request: Request, path: str = Query(max_length=4096)):
    source = get_runtime(request).documents.source(source_id)
    original = within_root(Path(source["path"]), path)
    return byte_response(read_source(original), original.name, request, download=True)
