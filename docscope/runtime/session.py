"""Authenticate local browser sessions and reject cross-origin filesystem access."""

import secrets
import threading
import time
from http.cookies import SimpleCookie
from urllib.parse import urlsplit

from starlette.responses import JSONResponse


class LocalSession:
    def __init__(self):
        self.bootstrap = secrets.token_urlsafe(32)
        self.token = secrets.token_urlsafe(32)
        self.csrf = secrets.token_urlsafe(32)
        self.bootstrap_used = False
        self.lock = threading.Lock()
        self.created = time.monotonic()
        self.cookie_name = "docscope_" + self.token[:12]

    def exchange(self, token: str) -> bool:
        with self.lock:
            if (
                self.bootstrap_used
                or time.monotonic() - self.created > 300
                or not secrets.compare_digest(token, self.bootstrap)
            ):
                return False
            self.bootstrap_used = True
            return True

    def authenticated(self, headers: dict[str, str]) -> bool:
        cookie = SimpleCookie()
        try:
            cookie.load(headers.get("cookie", ""))
        except Exception:
            return False
        value = cookie.get(self.cookie_name)
        token = value.value if value else headers.get("authorization", "").removeprefix("Bearer ")
        return secrets.compare_digest(token, self.token)


class LocalBoundary:
    """Apply the same boundary to existing/new APIs and WebSocket routes."""

    def __init__(self, app, session: LocalSession):
        self.app, self.session = app, session

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        headers = {key.decode().lower(): value.decode() for key, value in scope.get("headers", [])}
        host = headers.get("host", "")
        try:
            hostname = urlsplit("http://" + host).hostname
        except ValueError:
            hostname = None
        origin = headers.get("origin")
        expected_origin = "http://" + host
        error = None
        if hostname not in {"127.0.0.1", "localhost", "::1"}:
            error = (403, "invalid_host", "Only the local DocScope address is allowed.")
        elif origin and origin != expected_origin:
            error = (403, "invalid_origin", "Cross-origin access is not permitted.")
        path = scope.get("path", "")
        public = path == "/" or path.startswith("/static/") or path.startswith("/documents/")
        bootstrap = path == "/api/session" and scope.get("method") == "POST"
        if not error and not public and not bootstrap:
            if not self.session.authenticated(headers):
                error = (401, "session_required", "Launch DocScope to connect this browser.")
            elif scope["type"] == "websocket" and origin != expected_origin:
                error = (403, "invalid_origin", "A local WebSocket origin is required.")
            elif scope.get("method", "GET") not in {"GET", "HEAD", "OPTIONS"}:
                if not secrets.compare_digest(
                    headers.get("x-docscope-csrf", ""), self.session.csrf
                ):
                    error = (
                        403,
                        "csrf_required",
                        "The session's save token is missing or expired.",
                    )
        if error:
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            response = JSONResponse({"code": error[1], "message": error[2]}, status_code=error[0])
            return await response(scope, receive, send)

        async def secure_send(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"x-frame-options", b"DENY"),
                        (b"cache-control", b"no-store"),
                        (
                            b"content-security-policy",
                            b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self'; connect-src 'self'; worker-src 'self' blob:; frame-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
                        ),
                    ]
                )
            await send(message)

        await self.app(scope, receive, secure_send)
