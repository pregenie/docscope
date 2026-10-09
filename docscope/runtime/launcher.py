"""Single-instance, readiness-gated local application launcher."""

import json
import logging
import socket
import threading
import time
import webbrowser
from pathlib import Path

import httpx
import uvicorn
from filelock import FileLock, Timeout

from .files import atomic_write
from .paths import prepare_profile, profile_path


def launch(
    profile: str | Path | None = None,
    port: int = 0,
    open_browser: bool = True,
    log_level: str = "warning",
    config=None,
) -> None:
    root = profile_path(profile)
    prepare_profile(root)
    lock = FileLock(root / "instance.lock", timeout=0)
    instance = root / "instance.json"
    try:
        lock.acquire()
    except Timeout:
        try:
            info = json.loads(instance.read_text())
            response = httpx.post(
                info["url"] + "/api/local-launch",
                headers={
                    "Authorization": "Bearer " + info["token"],
                    "X-DocScope-CSRF": info["csrf"],
                },
                timeout=5,
                trust_env=False,
            )
            response.raise_for_status()
            url = info["url"] + "/#connect=" + response.json()["bootstrap"]
            if open_browser:
                webbrowser.open(url)
            else:
                print(url, flush=True)
            return
        except Exception as exc:
            raise RuntimeError(
                "DocScope is starting or already owns this profile. Try opening it again shortly."
            ) from exc
    sock = None
    try:
        from ..api.app import create_app

        app = create_app(root, config)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            if not port:
                raise
            sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        config = uvicorn.Config(
            app, host="127.0.0.1", port=sock.getsockname()[1], log_level=log_level, access_log=False
        )
        server = uvicorn.Server(config)
        app.state.shutdown = lambda: setattr(server, "should_exit", True)
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"

        def ready():
            deadline = time.monotonic() + 60
            while not server.started and not server.should_exit and time.monotonic() < deadline:
                time.sleep(0.05)
            if not server.started:
                return
            headers = {"Authorization": "Bearer " + app.state.session.token}
            try:
                response = httpx.get(
                    url + "/api/v1/health/ready", headers=headers, timeout=10, trust_env=False
                )
                if response.status_code != 200 or response.json().get("status") != "ready":
                    raise RuntimeError("DocScope did not become ready")
                atomic_write(
                    instance,
                    json.dumps(
                        {
                            "url": url,
                            "token": app.state.session.token,
                            "csrf": app.state.session.csrf,
                        }
                    ).encode(),
                )
                connect = url + "/#connect=" + app.state.session.bootstrap
                if open_browser:
                    webbrowser.open(connect)
                else:
                    print(connect, flush=True)
            except Exception:
                logging.getLogger(__name__).exception("Startup readiness failed")
                server.should_exit = True

        threading.Thread(target=ready, name="docscope-ready", daemon=True).start()
        server.run(sockets=[sock])
    finally:
        if sock:
            sock.close()
        if instance.exists():
            instance.unlink()
        lock.release()
