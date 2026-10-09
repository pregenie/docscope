"""Assemble platform installation artifacts with SHA-256 evidence."""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
dist = root / "dist"
arch = platform.machine().lower()
if sys.platform == "darwin":
    image = dist / f"DocScope-1.0.0-macOS-{arch}-development.dmg"
    staging = root / ".build/dmg"
    staging.mkdir(parents=True, exist_ok=True)
    destination = staging / "DocScope.app"
    if destination.exists():
        shutil.rmtree(destination)
    subprocess.run(["ditto", str(dist / "DocScope.app"), str(destination)], check=True)
    if not (staging / "Applications").exists():
        (staging / "Applications").symlink_to("/Applications")
    (staging / "READ ME.txt").write_text(
        "Drag DocScope to Applications, then open it. Your profile is stored separately.\nThis development build has not been signed with a release certificate or notarized.\n"
    )
    subprocess.run(
        [
            "hdiutil",
            "create",
            "-ov",
            "-volname",
            "DocScope",
            "-srcfolder",
            str(staging),
            "-format",
            "UDZO",
            str(image),
        ],
        check=True,
    )
elif sys.platform == "win32":
    compiler = shutil.which("ISCC") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    subprocess.run([compiler, str(root / "packaging/windows.iss")], check=True)
    image = dist / "DocScope-1.0.0-Windows-x64-setup.exe"
else:
    image = dist / "DocScope-1.0.0-Linux-x64.tar.gz"
    with tarfile.open(image, "w:gz") as archive:
        archive.add(dist / "DocScope", arcname="DocScope")
        archive.add(root / "packaging/linux/install.sh", arcname="install.sh")
manifest = {
    "artifact": image.name,
    "sha256": hashlib.file_digest(image.open("rb"), "sha256").hexdigest(),
    "bytes": image.stat().st_size,
    "platform": sys.platform,
    "architecture": arch,
    "signed_release": False,
}
image.with_suffix(image.suffix + ".json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps(manifest, indent=2))
