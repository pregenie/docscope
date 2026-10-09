"""Source grants, revision-aware ingestion, durable jobs and Markdown source saves."""

import fnmatch
import os
import stat
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..core.models import Document, DocumentStatus
from ..rendering.extract import extract, table_preview
from ..rendering.formats import detect
from .files import (
    DocumentError,
    atomic_write,
    decode_text,
    encode_text,
    read_source,
    revision,
    within_root,
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Documents:
    def __init__(self, runtime):
        self.runtime = runtime
        self.state = runtime.state
        self.storage = runtime.storage
        self.lock = runtime.lock

    def add_source(self, path: str) -> dict:
        root = Path(path).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise DocumentError("invalid_source", "Choose a folder containing documents.", 422)
        if root == Path(root.anchor) or root == Path.home():
            raise DocumentError(
                "invalid_source",
                "Choose a document folder, not the whole machine or home folder.",
                422,
            )
        if self.runtime.profile.is_relative_to(root) or root.is_relative_to(self.runtime.profile):
            raise DocumentError(
                "invalid_source", "The application profile cannot be scanned as a source.", 422
            )
        for existing in self.state.list("sources"):
            if Path(existing["path"]) == root:
                return existing
            if root.is_relative_to(Path(existing["path"])) or Path(existing["path"]).is_relative_to(
                root
            ):
                raise DocumentError(
                    "overlapping_source",
                    "This folder overlaps an existing source. Browse its subfolders instead.",
                    409,
                )
        source = {
            "id": uuid.uuid4().hex,
            "path": str(root),
            "name": root.name,
            "created_at": now(),
            "watch": False,
            "exclusions": [
                ".git",
                "node_modules",
                ".venv",
                "__pycache__",
                ".DS_Store",
                ".docscope-*",
            ],
        }
        self.state.put("sources", source["id"], source)
        return source

    def source(self, source_id: str) -> dict:
        source = self.state.get("sources", source_id)
        if source is None:
            raise DocumentError(
                "missing_source", "This source folder is no longer registered.", 404
            )
        return source

    def resolve(self, document_id: str) -> tuple[Document, Path]:
        doc = self.storage.get_document(document_id)
        if doc is None:
            raise DocumentError("missing_document", "This document is not in the library.", 404)
        if doc.metadata.get("managed"):
            path = within_root(self.runtime.profile / "imports", doc.metadata["managed"])
        else:
            source = self.source(doc.metadata.get("source_id", ""))
            root = Path(source["path"])
            if root.is_symlink() or not root.exists() or root.resolve() != root:
                raise DocumentError(
                    "missing_source", "The selected source folder has moved or is unavailable.", 404
                )
            path = within_root(root, doc.metadata["relative_path"])
        return doc, path

    def ingest(
        self, path: Path, source: dict | None = None, managed: str | None = None
    ) -> Document:
        if path.is_symlink():
            raise DocumentError("forbidden_path", "Linked files require a separate source.", 403)
        path = path.resolve()
        if source:
            self.source(source["id"])
            path = within_root(
                Path(source["path"]), path.relative_to(Path(source["path"])).as_posix()
            )
        spec = detect(path)
        if spec is None:
            raise DocumentError(
                "unsupported", "No readable preview is available for this format.", 415
            )
        data = read_source(path, spec.max_bytes)
        source_revision = revision(data)
        before = path.stat()
        with self.lock:
            existing = self.storage.get_document_by_path(str(path))
            if (
                existing
                and existing.content_hash == source_revision
                and existing.metadata.get("index_state") == "ready"
                and existing.metadata.get("preview_state") == "ready"
                and existing.metadata.get("source_identity") == [before.st_dev, before.st_ino]
                and existing.modified_at == datetime.fromtimestamp(before.st_mtime)
            ):
                if source:
                    self.source(source["id"])
                return existing
        if spec.renderer in {"pdf", "office", "image", "spreadsheet"}:
            from .worker import invoke

            text, meta = invoke(self.runtime.profile, data, path.name)
        else:
            text, meta = extract(data, path, spec)
        if spec.renderer == "office":
            from ..rendering.office import convert

            try:
                converted = convert(data, path.suffix.lower(), self.runtime.profile)
                from .worker import invoke

                pdf_text, pdf_meta = invoke(
                    self.runtime.profile, converted.read_bytes(), "preview.pdf"
                )
                text = text + "\n" + pdf_text
                meta.update(page_count=pdf_meta["page_count"], preview_state="ready")
                meta["warnings"] = [
                    w for w in meta["warnings"] if "pending Office conversion" not in w
                ]
            except DocumentError as exc:
                meta.update(preview_state="failed", preview_error=str(exc))
                meta["warnings"].append(str(exc))
        before = path.stat()
        if revision(read_source(path, spec.max_bytes)) != source_revision:
            raise DocumentError(
                "revision_conflict", "The file changed during indexing. Scan it again.", 409
            )
        with self.lock:
            if source:
                self.source(source["id"])
            existing = self.storage.get_document_by_path(str(path))
            if existing is None and source:
                # A rename on the same filesystem retains document identity and annotations.
                matches = [
                    item
                    for item in self.storage.find_by_source_identity(
                        source["id"], before.st_dev, before.st_ino
                    )
                    if not Path(item.path).exists()
                ]
                if len(matches) == 1:
                    existing = matches[0]
                    self.storage.update_document(existing.id, {"path": str(path)})
            preserved = existing.metadata if existing else {}
            meta = {
                **preserved,
                **meta,
                "source_revision": source_revision,
                "preview_state": meta.get("preview_state", "ready"),
                "index_state": "queued",
                "source_identity": [before.st_dev, before.st_ino],
            }
            if source:
                meta.update(
                    source_id=source["id"],
                    relative_path=path.relative_to(Path(source["path"])).as_posix(),
                )
            if managed:
                meta["managed"] = managed
            title = path.stem
            if spec.editable:
                title = next(
                    (line[2:].strip() for line in text.splitlines() if line.startswith("# ")), title
                )
            document = Document(
                id=existing.id if existing else uuid.uuid4().hex,
                path=str(path),
                title=title,
                content=text,
                format=spec.format,
                size=len(data),
                content_hash=source_revision,
                created_at=(
                    existing.created_at if existing else datetime.fromtimestamp(before.st_ctime)
                ),
                modified_at=datetime.fromtimestamp(before.st_mtime),
                category=existing.category if existing else None,
                tags=existing.tags if existing else [],
                metadata=meta,
                status=DocumentStatus.INDEXED,
            )
            self.storage.store_document(document)
            try:
                self.runtime.search.indexer.index_document(document)
                meta["index_state"] = "ready"
                document.indexed_at = datetime.now()
            except Exception as exc:
                meta["index_state"] = "failed"
                meta["index_error"] = str(exc)
            document.metadata = meta
            self.storage.store_document(document)
            return document

    def import_bytes(self, name: str, data: bytes) -> Document:
        if Path(name).name != name or "\\" in name or not detect(Path(name)):
            raise DocumentError("unsupported", "Choose a file with a supported extension.", 415)
        key = f"{uuid.uuid4().hex}/{name}"
        path = self.runtime.profile / "imports" / key
        path.parent.mkdir(mode=0o700)
        atomic_write(path, data)
        return self.ingest(path, managed=key)

    def start_scan(self, source_id: str, formats: list[str] | None = None) -> dict:
        self.source(source_id)
        with self.lock:
            for job in self.state.list("jobs"):
                if job.get("source_id") == source_id and job["state"] in {"queued", "processing"}:
                    return job
            job = {
                "id": uuid.uuid4().hex,
                "source_id": source_id,
                "formats": formats,
                "state": "queued",
                "created_at": now(),
                "processed": 0,
                "indexed": 0,
                "failed": 0,
                "skipped": 0,
                "discovered": 0,
                "errors": [],
                "cancel": False,
            }
            self.state.put("jobs", job["id"], job)
            self.runtime.executor.submit(self._scan, job["id"])
            return job

    def cancel(self, job_id: str) -> dict:
        with self.lock:
            job = self.state.get("jobs", job_id)
            if job is None:
                raise DocumentError("missing_job", "This scan job does not exist.", 404)
            job["cancel"] = True
            self.state.put("jobs", job_id, job)
            return job

    def _scan(self, job_id: str) -> None:
        job = self.state.get("jobs", job_id)
        try:
            source = self.source(job["source_id"])
            root = Path(source["path"])
            if not root.is_dir() or root.is_symlink():
                raise DocumentError("missing_source", "The source folder is unavailable.", 404)
            job.update(state="processing", started_at=now())
            self.state.put("jobs", job_id, job)
            seen = set()
            for directory, folders, names in os.walk(root, followlinks=False):
                folders[:] = [
                    name
                    for name in folders
                    if not any(fnmatch.fnmatch(name, rule) for rule in source["exclusions"])
                ]
                for name in names:
                    current = self.state.get("jobs", job_id)
                    if current.get("cancel") or self.runtime.stopping.is_set():
                        job["state"] = "cancelled" if current.get("cancel") else "interrupted"
                        return
                    path = Path(directory) / name
                    spec = detect(path)
                    if not spec or any(
                        fnmatch.fnmatch(name, rule) for rule in source["exclusions"]
                    ):
                        job["skipped"] += 1
                        continue
                    if (
                        job["formats"]
                        and spec.format.value not in job["formats"]
                        and path.suffix.lstrip(".") not in job["formats"]
                    ):
                        job["skipped"] += 1
                        continue
                    job["discovered"] += 1
                    job["current_file"] = str(path.relative_to(root))
                    try:
                        path = within_root(root, path.relative_to(root).as_posix())
                        seen.add(str(path))
                        document = self.ingest(path, source)
                        if document.metadata["index_state"] != "ready":
                            raise DocumentError(
                                "index_failed", "Preview available; search indexing failed.", 500
                            )
                        job["indexed"] += 1
                    except Exception as exc:
                        job["failed"] += 1
                        job["errors"].append(
                            {
                                "path": str(path),
                                "code": getattr(exc, "code", "failed"),
                                "message": str(exc),
                            }
                        )
                    job["processed"] += 1
                    with self.lock:
                        job["cancel"] = self.state.get("jobs", job_id).get("cancel", False)
                        self.state.put("jobs", job_id, job)
            # Preserve catalog identities for missing originals, but remove stale search hits.
            for document in self.storage.list_documents(limit=1000000):
                if (
                    document.metadata.get("source_id") == source["id"]
                    and document.path not in seen
                    and not Path(document.path).exists()
                ):
                    document.metadata["source_state"] = "missing"
                    self.storage.store_document(document)
                    self.runtime.search.delete_document(document.id)
            job["state"] = "completed_with_errors" if job["failed"] else "completed"
        except Exception as exc:
            job.update(state="failed", error=str(exc))
        finally:
            job["finished_at"] = now()
            self.state.put("jobs", job_id, job)

    def read(self, document_id: str, expected: str | None = None) -> tuple[Document, Path, bytes]:
        doc, path = self.resolve(document_id)
        spec = detect(path)
        data = read_source(path, spec.max_bytes if spec else 100 * 1024**2)
        actual = revision(data)
        if expected and expected.strip('"') != actual:
            raise DocumentError(
                "revision_conflict",
                "The original changed. Refresh to read the current revision.",
                409,
                current_revision=actual,
            )
        return doc, path, data

    def source_text(self, document_id: str) -> dict:
        doc, path, data = self.read(document_id)
        spec = detect(path)
        if not spec or not spec.editable:
            raise DocumentError("read_only", "Only Markdown files can be edited.", 415)
        content, meta = decode_text(data)
        return {
            "document_id": doc.id,
            "path": str(path),
            "content": content,
            "revision": revision(data),
            "editable": bool(path.stat().st_mode & 0o222),
            **meta,
        }

    def draft(self, document_id: str, editor_id: str, content: str, base_revision: str) -> dict:
        _, path = self.resolve(document_id)
        if not detect(path) or not detect(path).editable:
            raise DocumentError("read_only", "Only Markdown files can have editing drafts.", 415)
        if (
            len(content.encode("utf-8")) > 10 * 1024**2
            or not editor_id.isalnum()
            or len(editor_id) > 80
        ):
            raise DocumentError(
                "invalid_draft", "The draft is too large or has an invalid editor ID.", 422
            )
        value = {
            "document_id": document_id,
            "editor_id": editor_id,
            "content": content,
            "base_revision": base_revision,
            "updated_at": now(),
        }
        self.state.put("drafts", f"{document_id}:{editor_id}", value)
        return {k: v for k, v in value.items() if k != "content"}

    def save(self, document_id: str, content: str, expected: str | None, editor_id: str) -> dict:
        if not expected:
            raise DocumentError(
                "precondition_required", "A source revision is required to save.", 428
            )
        self.draft(document_id, editor_id, content, expected.strip('"'))
        with self.lock:
            doc, path, original = self.read(document_id, expected)
            spec = detect(path)
            if not spec or not spec.editable:
                raise DocumentError("read_only", "Only Markdown files can be edited.", 415)
            info = path.stat()
            if not info.st_mode & 0o222 or not os.access(path, os.W_OK):
                raise DocumentError(
                    "permission_denied", "This file is read-only. Use Save As.", 403
                )
            output = encode_text(content, original)
            if output != original:
                save_id = uuid.uuid4().hex
                backup = self.runtime.profile / "recovery" / f"{save_id}.md"
                atomic_write(backup, original)
                journal = {
                    "id": save_id,
                    "document_id": document_id,
                    "path": str(path),
                    "before": revision(original),
                    "after": revision(output),
                    "backup": str(backup),
                    "state": "prepared",
                    "created_at": now(),
                }
                self.state.put("saves", save_id, journal)

                def verify_original():
                    _, checked, current = self.read(document_id, expected)
                    current_info = checked.stat()
                    if checked != path or (current_info.st_dev, current_info.st_ino) != (
                        info.st_dev,
                        info.st_ino,
                    ):
                        raise DocumentError(
                            "revision_conflict", "The original was replaced externally.", 409
                        )

                atomic_write(
                    path, output, stat.S_IMODE(info.st_mode), before_replace=verify_original
                )
                journal["state"] = "written"
                self.state.put("saves", save_id, journal)
            source = self.state.get("sources", doc.metadata.get("source_id", ""))
            try:
                updated = self.ingest(path, source, doc.metadata.get("managed"))
                index_state = updated.metadata["index_state"]
            except Exception:
                index_state = "pending_repair"
            self.state.delete("drafts", f"{document_id}:{editor_id}")
            return {
                "saved": True,
                "revision": revision(output),
                "index_state": index_state,
                "document_id": document_id,
                "path": str(path),
            }

    def preview(
        self, document_id: str, expected: str | None = None, sheet: int = 0, offset: int = 0
    ) -> dict:
        doc, path, data = self.read(document_id, expected)
        spec = detect(path)
        if spec is None:
            raise DocumentError("unsupported", "This file does not have a supported preview.", 415)
        result = {
            "document_id": doc.id,
            "title": doc.title,
            "path": str(path),
            "source_revision": revision(data),
            "renderer": spec.renderer,
            "editable": spec.editable,
            "warnings": doc.metadata.get("warnings", []),
            "state": "ready",
        }
        if spec.renderer in {"markdown", "text", "code", "structured", "html", "notebook"}:
            result["content"], meta = decode_text(data)
            result.update(meta)
        elif spec.renderer == "table":
            result.update(table_preview(data, path.suffix.lower(), offset))
        elif spec.renderer == "spreadsheet":
            from .worker import invoke

            result.update(
                invoke(
                    self.runtime.profile, data, path.name, "spreadsheet", sheet=sheet, offset=offset
                )
            )
        else:
            result.update(
                {
                    k: v
                    for k, v in doc.metadata.items()
                    if k in {"page_count", "notes", "width", "height"}
                }
            )
        return result

    def recover(self) -> None:
        for job in self.state.list("jobs"):
            if job["state"] in {"queued", "processing"}:
                job.update(
                    state="interrupted", error="The application stopped. Retry to resume scanning."
                )
                self.state.put("jobs", job["id"], job)
        for journal in self.state.list("saves"):
            if journal["state"] not in {"prepared", "written"}:
                continue
            try:
                doc, path, data = self.read(journal["document_id"])
                if revision(data) == journal["after"]:
                    source = self.state.get("sources", doc.metadata.get("source_id", ""))
                    self.ingest(path, source, doc.metadata.get("managed"))
                    journal["state"] = "recovered"
                elif revision(data) == journal["before"]:
                    journal["state"] = "not_written"
                else:
                    journal["state"] = "conflict"
            except Exception as exc:
                journal["state"] = "recovery_required"
                journal["error"] = str(exc)
            self.state.put("saves", journal["id"], journal)
