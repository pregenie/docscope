"""Scanner API router"""

import asyncio
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from ...core.logging import get_logger
from ...core.models import DocumentStatus
from ...scanner import DocumentScanner
from ...search import SearchEngine
from ...storage import DocumentStore
from ..dependencies import get_scanner, get_search_engine, get_storage, rate_limiter, verify_token
from ..models import ErrorResponse, ScanRequest, ScanResponse
from .websocket import broadcast_document_found, manager

logger = get_logger(__name__)

router = APIRouter(prefix="/scanner", tags=["Scanner"], responses={400: {"model": ErrorResponse}})


@router.post("/scan", response_model=ScanResponse)
async def scan_documents(
    request: ScanRequest,
    background_tasks: BackgroundTasks,
    scanner: DocumentScanner = Depends(get_scanner),
    storage: DocumentStore = Depends(get_storage),
    search_engine: SearchEngine = Depends(get_search_engine),
    user_id: str | None = Depends(verify_token),
    _: None = Depends(rate_limiter),
):
    """Scan documents and add them to the system"""
    try:
        # Convert paths to Path objects
        paths = [Path(p) for p in request.paths]

        # Validate paths
        for path in paths:
            if not path.exists():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail=f"Path does not exist: {path}"
                )

        # Create a callback to broadcast documents as they're found
        async def document_callback(doc):
            if doc and doc.status == DocumentStatus.INDEXED:
                # Broadcast document details for table update
                doc_data = {
                    "id": doc.id,
                    "title": doc.title,
                    "path": doc.path,
                    "category": getattr(doc, "category", "General"),
                    "tags": getattr(doc, "tags", []),
                    "format": doc.format.value,
                    "size": doc.size,
                    "modified": doc.modified_at.isoformat() if doc.modified_at else "",
                }
                # Run async broadcast in background
                asyncio.create_task(broadcast_document_found(doc_data))

        # Perform scan with custom progress handling
        if request.incremental and request.since:
            result = scanner.incremental_scan(paths, since=request.since)
        else:
            # Pass formats if provided
            formats = request.formats if hasattr(request, "formats") else None

            # Set up progress callback
            def progress_callback(completed, total, current_file):
                # Broadcast progress updates
                update_msg = {
                    "type": "scan_update",
                    "scanned": completed,
                    "total": total,
                    "documents": (
                        len([d for d in result.documents if d])
                        if hasattr(result, "documents")
                        else 0
                    ),
                }
                asyncio.create_task(manager.broadcast(update_msg, topic="documents"))

            scanner.set_progress_callback(progress_callback)
            result = scanner.scan(paths, recursive=request.recursive, formats=formats)

        # Process and broadcast each document
        for doc in result.documents:
            if doc and doc.status == DocumentStatus.INDEXED:
                doc_data = {
                    "id": doc.id,
                    "title": doc.title,
                    "path": doc.path,
                    "category": getattr(doc, "category", "General"),
                    "tags": getattr(doc, "tags", []),
                    "format": doc.format.value,
                    "size": doc.size,
                    "modified": doc.modified_at.isoformat() if doc.modified_at else "",
                }
                asyncio.create_task(broadcast_document_found(doc_data))

        # Store documents in database
        stored = storage.store_scan_result(result)

        # Index documents in background
        background_tasks.add_task(index_scanned_documents, result.documents, search_engine)

        logger.info(
            f"Scanned {result.total} documents, "
            f"{result.successful} successful, "
            f"{result.failed} failed by user {user_id}"
        )

        return ScanResponse(
            total=result.total,
            successful=result.successful,
            failed=result.failed,
            skipped=result.skipped,
            errors=result.errors,
            duration=result.duration,
            documents_found=result.total,
            new_documents=stored,
            updated_documents=0,  # TODO: track updates
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Scan failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Scan operation failed"
        )


@router.get("/formats")
async def get_supported_formats(
    scanner: DocumentScanner = Depends(get_scanner), _: None = Depends(rate_limiter)
):
    """Get list of supported document formats"""
    try:
        formats = scanner.get_supported_formats()

        return {"formats": formats, "total": len(formats)}

    except Exception as e:
        logger.error(f"Failed to get formats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve supported formats",
        )


@router.post("/watch")
async def watch_directory(
    path: str,
    scanner: DocumentScanner = Depends(get_scanner),
    user_id: str | None = Depends(verify_token),
    _: None = Depends(rate_limiter),
):
    """Start watching a directory for changes"""
    try:
        # This would integrate with a file watcher service
        # For now, just return a placeholder response

        logger.info(f"Started watching {path} by user {user_id}")

        return {"message": f"Started watching directory: {path}", "status": "watching"}

    except Exception as e:
        logger.error(f"Failed to start watching: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start watching directory",
        )


async def index_scanned_documents(documents, search_engine: SearchEngine):
    """Background task to index scanned documents"""
    try:
        indexed = search_engine.index_documents(documents)
        logger.info(f"Indexed {indexed} scanned documents")
    except Exception as e:
        logger.error(f"Failed to index scanned documents: {e}")
