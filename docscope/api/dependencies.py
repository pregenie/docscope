"""API dependencies for dependency injection"""

from collections.abc import Generator

from fastapi import HTTPException, Request, status
from fastapi.security import HTTPBearer

from ..core.config import Config
from ..core.logging import get_logger
from ..scanner import DocumentScanner
from ..search import SearchEngine
from ..storage import DocumentStore
from ..storage.database import DatabaseManager
from .config import api_config

logger = get_logger(__name__)


# Security
security = HTTPBearer(auto_error=False)


def get_runtime(request):
    """Return the application-owned runtime, never a process-global second profile."""
    if getattr(request.app.state, "runtime", None) is None:
        from ..runtime.context import RuntimeContext

        request.app.state.runtime = RuntimeContext(
            request.app.state.profile, request.app.state.config
        )
    return request.app.state.runtime


async def init_dependencies(app):
    if getattr(app.state, "runtime", None) is None:
        from ..runtime.context import RuntimeContext

        app.state.runtime = RuntimeContext(app.state.profile, app.state.config)


async def cleanup_dependencies(app):
    if getattr(app.state, "runtime", None) is not None:
        app.state.runtime.close()
        app.state.runtime = None


def get_config(request: Request) -> Config:
    return get_runtime(request).config


def get_db_manager(request: Request) -> DatabaseManager:
    return get_runtime(request).storage.db_manager


def get_db(request: Request) -> Generator:
    with get_db_manager(request).session_scope() as session:
        yield session


def get_storage(request: Request) -> DocumentStore:
    return get_runtime(request).storage


def get_search_engine(request: Request) -> SearchEngine:
    return get_runtime(request).search


def get_scanner(request: Request) -> DocumentScanner:
    return DocumentScanner(get_config(request).scanner)


def verify_token(request: Request) -> str:
    # LocalBoundary authenticates every API and WebSocket before dependencies run.
    return "local-user"


class RateLimiter:
    """Simple rate limiter dependency"""

    def __init__(self):
        self.requests = {}

    def __call__(self, request: Request):
        """Bound local API request bursts without an external service."""
        import time
        from collections import deque

        if not api_config.rate_limit_enabled:
            return
        now = time.monotonic()
        bucket = getattr(request.app.state, "request_times", None)
        if bucket is None:
            bucket = deque()
            request.app.state.request_times = bucket
        while bucket and bucket[0] < now - api_config.rate_limit_period:
            bucket.popleft()
        if len(bucket) >= 1000:
            raise HTTPException(status_code=429, detail="Too many requests; try again shortly.")
        bucket.append(now)


# Create rate limiter instance
rate_limiter = RateLimiter()


class Pagination:
    """Pagination parameters dependency"""

    def __init__(self, page: int = 1, page_size: int = api_config.default_page_size):
        """Initialize pagination parameters

        Args:
            page: Page number (1-indexed)
            page_size: Items per page
        """
        if page < 1:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Page must be >= 1")

        if page_size < 1 or page_size > api_config.max_page_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Page size must be between 1 and {api_config.max_page_size}",
            )

        self.page = page
        self.page_size = page_size
        self.offset = (page - 1) * page_size
        self.limit = page_size
