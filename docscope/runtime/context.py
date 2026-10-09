"""One profile and one set of services shared by the API, jobs and launcher."""

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..core.config import Config
from ..search import SearchEngine
from ..storage import DocumentStore
from ..storage.state import StateStore


class RuntimeContext:
    def __init__(self, profile: str | Path | None = None, config: Config | None = None):
        self.config = config or Config(profile=profile)
        self.profile = self.config.profile
        from filelock import FileLock, Timeout

        self.profile_lock = FileLock(self.profile / "runtime.lock", timeout=0)
        try:
            self.profile_lock.acquire()
        except Timeout as exc:
            raise RuntimeError(
                "This profile is open in DocScope. Use its browser, or quit before CLI maintenance."
            ) from exc
        self.lock = threading.RLock()
        self.storage = DocumentStore(self.config.storage)
        self.storage.initialize()
        self.state = StateStore(self.storage.db_manager.engine)
        self.search = SearchEngine(str(self.profile / "search_index"))
        self.search.lock = self.lock
        if self.search.indexer.requires_rebuild or (
            self.storage.count_documents() and not self.search.get_stats()["total_documents"]
        ):
            offset = 0
            while documents := self.storage.list_documents(limit=100, offset=offset):
                self.search.index_documents(documents)
                offset += len(documents)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="docscope-jobs")
        self.stopping = threading.Event()
        from .documents import Documents

        self.documents = Documents(self)
        self.documents.recover()
        from .management import SourceWatcher

        self.watcher = SourceWatcher(self)

    def close(self) -> None:
        self.stopping.set()
        self.watcher.close()
        self.executor.shutdown(wait=True, cancel_futures=True)
        self.storage.close()
        self.search.indexer.doc_index.close()
        self.search.indexer.suggestion_index.close()
        self.profile_lock.release()
