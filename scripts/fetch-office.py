"""Download and unpack the pinned Office runtime into build staging, never system paths."""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / "packaging/office-lock.json").read_text())
architecture = "arm64" if platform.machine().lower() in {"arm64", "aarch64"} else "x86_64"
item = manifest[f"{sys.platform}-{architecture}"]
stage = root / ".build/vendor"
stage.mkdir(parents=True, exist_ok=True)
archive = stage / Path(item["path"]).name
if not archive.exists():
    urllib.request.urlretrieve(manifest["base_url"] + item["path"], archive)
if hashlib.file_digest(archive.open("rb"), "sha256").hexdigest() != item["sha256"]:
    raise SystemExit("Office archive checksum mismatch; build stopped.")
if sys.platform == "darwin":
    output = stage / "LibreOffice.app"
    if not output.exists():
        mount = stage / "office-mount"
        subprocess.run(
            [
                "hdiutil",
                "attach",
                str(archive),
                "-nobrowse",
                "-readonly",
                "-mountpoint",
                str(mount),
            ],
            check=True,
        )
        try:
            subprocess.run(["ditto", str(mount / "LibreOffice.app"), str(output)], check=True)
        finally:
            subprocess.run(["hdiutil", "detach", str(mount)], check=True)
elif sys.platform == "win32":
    output = stage / "office"
    if not (output / "program/soffice.exe").exists():
        extracted = stage / "office-msi"
        extracted.mkdir(exist_ok=True)
        subprocess.run(["msiexec", "/a", str(archive), "/qn", f"TARGETDIR={extracted}"], check=True)
        found = next(extracted.rglob("soffice.exe"))
        shutil.copytree(found.parent.parent, output, dirs_exist_ok=True)
else:
    output = stage / "office"
    if not (output / "program/soffice").exists():
        extracted = stage / "office-debs"
        extracted.mkdir(exist_ok=True)
        with tarfile.open(archive) as package:
            package.extractall(extracted, filter="data")
        destination = stage / "office-root"
        destination.mkdir(exist_ok=True)
        for deb in sorted(extracted.rglob("*.deb")):
            subprocess.run(["dpkg-deb", "--extract", str(deb), str(destination)], check=True)
        found = next(destination.rglob("program/soffice"))
        shutil.copytree(found.parent.parent, output, dirs_exist_ok=True)
print(output)
