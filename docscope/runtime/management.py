"""Recoverable profile backup and source watching."""

import hashlib
import json
import sqlite3
import tempfile
import threading
import time
import uuid
import zipfile
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from .files import DocumentError, atomic_write, within_root


def backup(runtime) -> dict:
    destination = (
        runtime.profile
        / "backups"
        / f"docscope-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}.zip"
    )
    with runtime.lock, tempfile.TemporaryDirectory(dir=runtime.profile / "cache") as temporary:
        folder = Path(temporary)
        connection = sqlite3.connect(runtime.config.storage.sqlite["path"])
        snapshot = sqlite3.connect(folder / "docscope.db")
        try:
            connection.backup(snapshot)
        finally:
            snapshot.close()
            connection.close()
        files = [(folder / "docscope.db", "docscope.db")]
        if Path(runtime.config.config_file).exists():
            files.append((Path(runtime.config.config_file), "config.yaml"))
        for name in ["imports", "recovery"]:
            for path in (runtime.profile / name).rglob("*"):
                if path.is_file() and not path.is_symlink():
                    files.append((path, path.relative_to(runtime.profile).as_posix()))
        manifest = {
            "schema": 1,
            "created_at": time.time(),
            "files": {},
            "referenced_originals_included": False,
        }
        staging = folder / "backup.zip"
        with zipfile.ZipFile(staging, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path, relative in files:
                data = path.read_bytes()
                archive.writestr(relative, data)
                manifest["files"][relative] = hashlib.sha256(data).hexdigest()
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        # Read every member back before publishing a recovery artifact.
        with zipfile.ZipFile(staging) as archive:
            if archive.testzip() is not None:
                raise DocumentError("backup_failed", "Backup verification failed.", 500)
        staging.replace(destination)
    return {"path": str(destination), "files": len(files), "includes_originals": False}


def restore(archive_path: Path, destination: Path) -> None:
    """Restore only into a new, empty profile; never merge over existing data."""
    if destination.exists() and any(destination.iterdir()):
        raise DocumentError(
            "destination_exists", "Restore requires a new, empty profile folder.", 409
        )
    with zipfile.ZipFile(archive_path) as archive:
        if sum(i.file_size for i in archive.infolist()) > 10 * 1024**3:
            raise DocumentError("too_large", "This backup exceeds the restore limit.", 413)
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("schema") != 1:
            raise DocumentError("invalid_backup", "This backup version is not supported.", 422)
        members = {}
        for relative, digest in manifest["files"].items():
            if relative not in {"docscope.db", "config.yaml"} and not relative.startswith(
                ("imports/", "recovery/")
            ):
                raise DocumentError(
                    "invalid_backup", "The backup contains an unexpected file.", 422
                )
            within_root(destination, relative)
            data = archive.read(relative)
            if hashlib.sha256(data).hexdigest() != digest:
                raise DocumentError("invalid_backup", "A backup checksum does not match.", 422)
            members[relative] = data
        if "docscope.db" not in members:
            raise DocumentError("invalid_backup", "The backup has no catalog.", 422)
        destination.mkdir(parents=True, exist_ok=True, mode=0o700)
        for relative, data in members.items():
            if relative == "config.yaml":
                import yaml

                config = yaml.safe_load(data) or {}
                config.setdefault("storage", {}).setdefault("sqlite", {})["path"] = str(
                    destination / "docscope.db"
                )
                data = yaml.safe_dump(config).encode()
            path = within_root(destination, relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(path, data)
        # Managed document paths move with the restored profile; source roots remain explicit.
        with sqlite3.connect(destination / "docscope.db") as connection:
            for key, metadata in connection.execute("SELECT id, doc_metadata FROM documents"):
                meta = json.loads(metadata or "{}")
                if meta.get("managed"):
                    connection.execute(
                        "UPDATE documents SET path=? WHERE id=?",
                        (str(destination / "imports" / meta["managed"]), key),
                    )


class SourceWatcher:
    def __init__(self, runtime):
        self.runtime = runtime
        self.observer = Observer()
        self.pending = {}
        self.lock = threading.Lock()
        self.watches = {}
        self.observer.start()
        self.thread = threading.Thread(target=self._flush, name="docscope-watch", daemon=True)
        self.thread.start()
        self.refresh()

    def refresh(self):
        self.observer.unschedule_all()
        owner = self
        for source in self.runtime.state.list("sources"):
            if not source.get("watch") or not Path(source["path"]).is_dir():
                continue

            class Handler(FileSystemEventHandler):
                def __init__(self, source_id):
                    self.source_id = source_id

                def on_any_event(self, event):
                    if event.event_type not in {"created", "modified", "deleted", "moved"}:
                        return
                    if Path(event.src_path).name.startswith(".docscope-"):
                        return
                    with owner.lock:
                        owner.pending[self.source_id] = time.monotonic()

            self.observer.schedule(Handler(source["id"]), source["path"], recursive=True)

    def _flush(self):
        while not self.runtime.stopping.wait(1):
            with self.lock:
                ready = [
                    key for key, stamp in self.pending.items() if time.monotonic() - stamp > 0.8
                ]
            for key in ready:
                active = any(
                    job.get("source_id") == key and job["state"] in {"queued", "processing"}
                    for job in self.runtime.state.list("jobs")
                )
                if active:
                    continue
                with self.lock:
                    self.pending.pop(key, None)
                try:
                    source = self.runtime.documents.source(key)
                    if source.get("watch"):
                        self.runtime.documents.start_scan(key)
                except DocumentError:
                    pass

    def close(self):
        self.observer.stop()
        self.observer.join(timeout=5)
        self.thread.join(timeout=5)
