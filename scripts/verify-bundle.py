"""Exercise the frozen program from an unrelated working directory and fresh profile."""

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from io import BytesIO
from pathlib import Path

import httpx
from docx import Document
from pypdf import PdfReader

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--executable", type=Path)
parser.add_argument("--report", type=Path, default=root / ".build/bundle-verification.json")
args = parser.parse_args()
executable = (
    root / "dist/DocScope.app/Contents/MacOS/DocScope"
    if sys.platform == "darwin"
    else root / "dist/DocScope" / ("DocScope.exe" if sys.platform == "win32" else "DocScope")
)
if args.executable:
    executable = args.executable.resolve(strict=True)
report = {
    "platform": platform.platform(),
    "executable": str(executable),
    "checks": [],
    "signed_release": False,
}
with tempfile.TemporaryDirectory(prefix="docscope-bundle-") as temporary:
    folder = Path(temporary)
    profile = folder / "profile"
    originals = folder / "My documents"
    originals.mkdir()
    source = originals / "Guide.md"
    source.write_bytes(b"# Frozen application\r\n\r\nSearchable nebula.\r\n")
    env = {**os.environ, "DOCSCOPE_PROFILE": str(profile)}
    if os.name != "nt":
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    subprocess.run(
        [str(executable), "--version"],
        cwd=folder,
        env=env,
        check=True,
        capture_output=True,
        timeout=30,
    )
    report["checks"].append("frozen CLI runs without Python on PATH")
    log = (root / ".build/bundle.log").open("w")
    process = None

    def start():
        process = subprocess.Popen(
            [str(executable), "start", "--no-browser"], cwd=folder, env=env, stdout=log, stderr=log
        )
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"Frozen app exited {process.returncode}; see .build/bundle.log")
            try:
                instance = json.loads((profile / "instance.json").read_text())
                client = httpx.Client(
                    base_url=instance["url"],
                    headers={
                        "Authorization": "Bearer " + instance["token"],
                        "X-DocScope-CSRF": instance["csrf"],
                    },
                    timeout=110,
                    trust_env=False,
                )
                if client.get("/api/v1/health/ready").json()["status"] == "ready":
                    return process, client
            except (FileNotFoundError, json.JSONDecodeError, httpx.HTTPError):
                pass
            time.sleep(0.1)
        process.terminate()
        raise RuntimeError("Frozen app never became ready")

    try:
        process, client = start()
        report["checks"].append("fresh profile, unrelated cwd, authenticated readiness")
        for asset in [
            "/",
            "/static/vendor/app.js",
            "/static/vendor/app.css",
            "/static/vendor/pdf.worker.min.mjs",
        ]:
            assert client.get(asset).status_code == 200, asset
        report["checks"].append("offline UI and PDF assets present")
        selection = client.post("/api/v1/source-selections", json={"path": str(originals)}).json()
        registered = client.post(
            "/api/v1/sources", json={"selection_id": selection["selection_id"]}
        ).json()
        entries = client.get(f'/api/v1/sources/{registered["id"]}/entries').json()
        assert entries["items"][0]["name"] == "Guide.md"
        opened = client.post(
            f'/api/v1/sources/{registered["id"]}/open', json={"path": "Guide.md"}
        ).json()
        key = opened["document_id"]
        preview = client.get(f"/api/v1/documents/{key}/preview").json()
        assert preview["renderer"] == "markdown"
        response = client.put(
            f"/api/v1/documents/{key}/source",
            headers={"If-Match": preview["source_revision"]},
            json={
                "content": "# Frozen save\n\nSearchable nebula updated.\n",
                "editor_id": "verification",
            },
        )
        assert response.status_code == 200, response.text
        assert source.read_bytes() == b"# Frozen save\r\n\r\nSearchable nebula updated.\r\n"
        assert client.get("/api/v1/search", params={"q": "nebula"}).json()["total"] == 1
        report["checks"].append("folder browse, read, CRLF-preserving edit, indexed search")
        document = Document()
        document.add_heading("Frozen Office preview", 0)
        document.add_paragraph("Readable bundled conversion.")
        data = BytesIO()
        document.save(data)
        response = client.post(
            "/api/v1/documents/upload", files={"file": ("Sample.docx", data.getvalue())}
        )
        assert response.status_code == 201, response.text
        office = response.json()
        rendition = client.get(f'/api/v1/documents/{office["id"]}/rendition')
        assert rendition.status_code == 200, rendition.text[:500]
        assert (
            "Frozen Office preview" in PdfReader(BytesIO(rendition.content)).pages[0].extract_text()
        )
        report["checks"].append("bundled Office converter and frozen parser worker")
        second = subprocess.run(
            [str(executable), "start", "--no-browser"],
            cwd=folder,
            env=env,
            capture_output=True,
            timeout=20,
        )
        assert second.returncode == 0 and process.poll() is None
        report["checks"].append("second launch reuses existing instance")
        assert client.post("/api/v1/backups").status_code == 201
        client.post("/api/v1/quit")
        client.close()
        process.wait(timeout=20)
        process, client = start()
        assert (
            client.get(f"/api/v1/documents/{key}/source")
            .json()["content"]
            .startswith("# Frozen save")
        )
        report["checks"].append("backup, clean quit, restart, retained source/catalog")
        client.post("/api/v1/quit")
        client.close()
        process.wait(timeout=20)
        report["result"] = "passed"
    finally:
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        log.close()
args.report.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
