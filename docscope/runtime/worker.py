"""Bound expensive document parsing in a disposable process."""

import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from .files import DocumentError


def invoke(profile: Path, data: bytes, name: str, operation: str = "extract", **options):
    with tempfile.TemporaryDirectory(prefix="parse-", dir=profile / "cache") as folder:
        work = Path(folder)
        source = work / "source"
        source.write_bytes(data)
        request = work / "request.json"
        output = work / "result.json"
        request.write_text(
            json.dumps(
                {
                    "source": str(source),
                    "name": name,
                    "output": str(output),
                    "operation": operation,
                    "options": options,
                }
            )
        )
        command = (
            [sys.executable, "--parse-worker", str(request)]
            if getattr(sys, "frozen", False)
            else [sys.executable, "-m", "docscope.runtime.worker", str(request)]
        )
        process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            start_new_session=os.name != "nt",
        )
        try:
            _, errors = process.communicate(timeout=45)
        except subprocess.TimeoutExpired as exc:
            if os.name != "nt":
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
            process.communicate()
            raise DocumentError(
                "preview_timeout",
                "Parsing exceeded its time limit. The original is unchanged.",
                422,
            ) from exc
        if process.returncode or not output.exists():
            raise DocumentError(
                "parse_failed",
                "This file could not be parsed within the supported resource limits.",
                422,
            )
        if output.stat().st_size > 128 * 1024**2:
            raise DocumentError(
                "too_large", "Extracted document content exceeds the supported limit.", 413
            )
        result = json.loads(output.read_text())
        if "error" in result:
            error = result["error"]
            raise DocumentError(error["code"], error["message"], error["status"])
        return result["result"]


def main(request_path: str) -> None:
    if os.name != "nt":
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (40, 40))
        resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024**2, 128 * 1024**2))
        # macOS virtual address reservations are large; Linux can bound address space directly.
        if sys.platform.startswith("linux"):
            resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2, 1536 * 1024**2))
    request = json.loads(Path(request_path).read_text())
    try:
        from ..rendering.extract import extract, spreadsheet
        from ..rendering.formats import detect

        data = Path(request["source"]).read_bytes()
        name = Path(request["name"])
        if request["operation"] == "extract":
            result = extract(data, name, detect(name))
        elif request["operation"] == "spreadsheet":
            result = spreadsheet(data, name.suffix.lower(), **request["options"])
        else:
            raise DocumentError("invalid_operation", "Unknown worker operation.", 422)
        response = {"result": result}
    except Exception as exc:
        response = {
            "error": {
                "code": getattr(exc, "code", "invalid_file"),
                "message": str(exc) or "This file is malformed.",
                "status": getattr(exc, "status", 422),
            }
        }
    Path(request["output"]).write_text(json.dumps(response))


if __name__ == "__main__":
    main(sys.argv[1])
