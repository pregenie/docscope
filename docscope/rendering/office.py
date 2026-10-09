"""Revision-keyed Office conversion using a private, bundled LibreOffice runtime."""

import os
import signal
import subprocess
import sys
import tempfile
import threading
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from ..runtime.files import DocumentError, atomic_write, revision
from .extract import check_container

_conversion_lock = threading.Lock()


def converter_path() -> Path | None:
    resources = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    configured = os.environ.get("DOCSCOPE_OFFICE_RUNTIME")
    roots = ([Path(configured)] if configured else []) + [
        resources.parent / "Resources" / "office" / "LibreOffice.app",
        resources / "office",
        resources / ".build" / "vendor" / "LibreOffice.app",
    ]
    for root in roots:
        for relative in [
            "Contents/MacOS/soffice",
            "program/soffice.exe",
            "program/soffice",
            "soffice",
        ]:
            path = root / relative
            if path.is_file():
                return path
    return None


def convert(data: bytes, suffix: str, profile: Path) -> Path:
    check_container(data)
    key = revision(data)
    destination = profile / "cache" / f"office-26.2.6-{key}.pdf"
    if destination.is_file():
        return destination
    executable = converter_path()
    if executable is None:
        raise DocumentError(
            "converter_missing",
            "The Office preview runtime is missing. Repair or reinstall DocScope.",
            503,
        )
    with _conversion_lock:
        if destination.is_file():
            return destination
        with tempfile.TemporaryDirectory(prefix="office-", dir=profile / "cache") as folder:
            work = Path(folder).resolve()
            source = work / ("document" + suffix)
            source.write_bytes(data)
            settings = work / "user" / "user"
            settings.mkdir(parents=True)
            # Never execute document macros or automatically update linked content.
            (settings / "registrymodifications.xcu").write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Calc/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>0</value></prop></item>
<item oor:path="/org.openoffice.Office.Writer/Content/Update"><prop oor:name="Link" oor:op="fuse"><value>2</value></prop></item>
</oor:items>"""
            )
            command = [
                str(executable),
                f"-env:UserInstallation={(work / 'user').as_uri()}",
                "--headless",
                "--nologo",
                "--nodefault",
                "--nofirststartwizard",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                str(work),
                str(source),
            ]
            if sys.platform == "darwin":
                # The child cannot fetch network resources or read other user documents.
                root = executable.parents[2]
                sandbox = f"""(version 1)(allow default)(deny network*)(allow network* (local unix-socket) (remote unix-socket))(deny file-read* (subpath "/Users") (subpath "/Volumes") (subpath "/private/tmp") (subpath "/private/var/folders"))(allow file-read-metadata)(allow file-read* (subpath "{root}") (subpath "{work}") (subpath "/Users/Shared"))(deny file-write* (subpath "/Users") (subpath "/Volumes") (subpath "/private/tmp") (subpath "/private/var/folders"))(allow file-write* (subpath "{work}") (literal "/dev/null") (regex #"^/OSL_PIPE_"))"""
                command = ["/usr/bin/sandbox-exec", "-p", sandbox, *command]
            env = {
                key: os.environ[key]
                for key in ("PATH", "SYSTEMROOT", "WINDIR", "LANG", "LC_ALL")
                if key in os.environ
            }
            env.update(
                HOME=str(work),
                TMPDIR=str(work) + "/",
                TEMP=str(work),
                TMP=str(work),
                SAL_USE_VCLPLUGIN="svp",
            )
            process = subprocess.Popen(
                command,
                env=env,
                cwd=work,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=os.name != "nt",
            )
            try:
                stdout, stderr = process.communicate(timeout=90)
            except subprocess.TimeoutExpired as exc:
                if os.name != "nt":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                process.communicate()
                raise DocumentError(
                    "preview_timeout",
                    "Office conversion timed out. The original remains available.",
                    422,
                ) from exc
            output = work / "document.pdf"
            if process.returncode or not output.is_file():
                raise DocumentError(
                    "preview_failed",
                    "This Office document could not be rendered. It may be damaged or password protected.",
                    422,
                )
            if output.stat().st_size > 100 * 1024**2:
                raise DocumentError("too_large", "The Office preview exceeds 100 MiB.", 413)
            pdf = output.read_bytes()
            pages = len(PdfReader(BytesIO(pdf)).pages)
            limit = 500 if suffix in {".pptx", ".ppt", ".odp"} else 1000
            if pages > limit:
                raise DocumentError("too_large", f"The Office preview exceeds {limit} pages.", 413)
            atomic_write(destination, pdf)
            return destination
