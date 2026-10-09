"""Catalog operations backed by immutable originals and explicit source grants."""

from fastapi import APIRouter, File, Query, Request, UploadFile
from pydantic import BaseModel, Field

from ...runtime.files import DocumentError
from ..dependencies import get_runtime

router = APIRouter(prefix="/documents", tags=["Documents"])


def response(doc):
    value = doc.to_dict()
    return value


@router.get("")
def list_documents(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    format: str | None = None,
    category: str | None = None,
):
    runtime = get_runtime(request)
    filters = {"format": format, "category": category}
    documents = runtime.storage.list_documents(
        limit=page_size, offset=(page - 1) * page_size, **filters
    )
    total = runtime.storage.count_documents(**filters)
    return {
        "items": [response(doc) for doc in documents],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


@router.post("/upload", status_code=201)
async def upload_document(request: Request, file: UploadFile = File(...)):
    from pathlib import Path

    from ...rendering.formats import detect

    spec = detect(Path(file.filename or ""))
    if spec is None:
        raise DocumentError("unsupported", "This file extension is not supported.", 415)
    data = await file.read(spec.max_bytes + 1)
    if len(data) > spec.max_bytes:
        raise DocumentError("too_large", "This file exceeds the supported size limit.", 413)
    from starlette.concurrency import run_in_threadpool

    document = await run_in_threadpool(
        get_runtime(request).documents.import_bytes, file.filename, data
    )
    return response(document)


@router.get("/{document_id}")
def get_document(document_id: str, request: Request):
    doc = get_runtime(request).storage.get_document(document_id)
    if doc is None:
        raise DocumentError("missing_document", "This document is not in the library.", 404)
    return response(doc)


class AnnotationBody(BaseModel):
    category: str | None = Field(None, max_length=100)
    tags: list[str] = Field(default_factory=list, max_length=100)


@router.patch("/{document_id}")
def annotate(document_id: str, body: AnnotationBody, request: Request):
    runtime = get_runtime(request)
    with runtime.lock:
        doc, _ = runtime.documents.resolve(document_id)
        doc.category, doc.tags = body.category, body.tags
        runtime.storage.store_document(doc)
        runtime.search.indexer.index_document(doc)
    return response(doc)


@router.delete("/{document_id}", status_code=204)
def remove_document(document_id: str, request: Request):
    runtime = get_runtime(request)
    with runtime.lock:
        if not runtime.storage.get_document(document_id):
            raise DocumentError("missing_document", "This document is not in the library.", 404)
        runtime.search.delete_document(document_id)
        runtime.storage.delete_document(document_id)


@router.get("/{document_id}/download")
def download_document(document_id: str, request: Request):
    from .reader import byte_response

    _, path, data = get_runtime(request).documents.read(document_id)
    return byte_response(data, path.name, request, download=True)
