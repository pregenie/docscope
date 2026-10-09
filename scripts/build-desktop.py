"""Build a native standalone application. Release signing is a separate mandatory gate."""

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

import psutil

parser = argparse.ArgumentParser()
parser.add_argument("--office", type=Path)
parser.add_argument("--console", action="store_true")
parser.add_argument("--output", type=Path, help="Build into a separate candidate directory")
parser.add_argument("--icon", type=Path, help="Override the native application icon")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
os.chdir(root)
output = (args.output or root / "dist").resolve()
for process in psutil.process_iter(["exe"]):
    executable = process.info.get("exe")
    if executable and Path(executable).is_relative_to(output):
        raise SystemExit(
            "An application in this output directory is running. Use --output with a new "
            "candidate directory, or quit that application before replacing its bundle."
        )
if not (root / "docscope/web/static/vendor/app.js").is_file():
    raise SystemExit("Run npm ci && npm run build first.")
office = args.office or root / ".build/vendor" / (
    "LibreOffice.app" if sys.platform == "darwin" else "office"
)
if not office.exists():
    raise SystemExit("Run python scripts/fetch-office.py first; Office cannot be omitted.")
work = root / ".build/desktop"
work.mkdir(parents=True, exist_ok=True)
project_notices = work / "licenses" / "DocScope"
project_notices.mkdir(parents=True, exist_ok=True)
for filename in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
    shutil.copyfile(root / filename, project_notices / filename)
shutil.copytree(root / "LICENSES", project_notices / "LICENSES", dirs_exist_ok=True)
icon_extension = {"darwin": ".icns", "win32": ".ico"}.get(sys.platform, ".png")
icon = args.icon or root / "packaging/icons" / f"docscope{icon_extension}"
if args.icon and not icon.is_file():
    raise SystemExit(f"Icon file does not exist: {icon}")
packages = []
notices = work / "notices"
notices.mkdir(exist_ok=True)
for distribution in importlib.metadata.distributions():
    name = distribution.metadata.get("Name", "unknown")
    packages.append(
        {
            "name": name,
            "version": distribution.version,
            "license": distribution.metadata.get("License-Expression")
            or distribution.metadata.get("License", ""),
        }
    )
    for file in distribution.files or []:
        if any(
            word in str(file).lower() for word in ["license", "copying", "notice"]
        ) and ".dist-info/" in str(file):
            source = Path(distribution.locate_file(file))
            if source.is_file():
                destination = notices / name / str(file).split(".dist-info/")[-1]
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, destination)
(work / "runtime-manifest.json").write_text(
    json.dumps(
        {
            "python": sys.version,
            "platform": sys.platform,
            "architecture": platform.machine(),
            "packages": packages,
            "office": json.loads((root / "packaging/office-lock.json").read_text()),
            "signed_release": False,
        },
        indent=2,
    )
)
command = [
    sys.executable,
    "-m",
    "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onedir",
    "--name",
    "DocScope",
    "--distpath",
    str(output),
    "--workpath",
    str(work / "pyinstaller"),
    "--specpath",
    str(work),
    "--add-data",
    f'{root/"docscope/web/static"}{os.pathsep}docscope/web/static',
    "--add-data",
    f'{work/"runtime-manifest.json"}{os.pathsep}.',
    "--add-data",
    f"{notices}{os.pathsep}notices",
    "--add-data",
    f'{work / "licenses"}{os.pathsep}licenses',
    "--collect-all",
    "whoosh",
    "--collect-all",
    "docx",
    "--collect-all",
    "pptx",
    "--collect-all",
    "openpyxl",
    "--collect-all",
    "pypdf",
    "--collect-all",
    "uvicorn",
    "--collect-all",
    "watchdog",
    "--hidden-import",
    "xlrd",
    "--hidden-import",
    "odf",
    "--hidden-import",
    "PIL.Image",
    "--hidden-import",
    "docscope.runtime.worker",
    "--exclude-module",
    "pytest",
    "--exclude-module",
    "weasyprint",
    "--exclude-module",
    "numpy",
    "--exclude-module",
    "matplotlib",
    "--exclude-module",
    "tkinter",
]
if icon.is_file():
    if sys.platform in {"darwin", "win32"}:
        command += ["--icon", str(icon.resolve())]
    else:
        icons = work / "icons"
        icons.mkdir(exist_ok=True)
        shutil.copyfile(icon, icons / "docscope.png")
        command += ["--add-data", f"{icons}{os.pathsep}icons"]
if not args.console and sys.platform in {"darwin", "win32"}:
    command.append("--windowed")
if sys.platform == "darwin":
    command += ["--osx-bundle-identifier", "io.docscope.desktop"]
command.append(str(root / "packaging/entry.py"))
subprocess.run(command, check=True)
if sys.platform == "darwin" and not args.console:
    bundle = output / "DocScope.app"
    resources = bundle / "Contents/Frameworks"
else:
    bundle = output / "DocScope"
    resources = bundle / "_internal"
# Copy the vendor app intact, including its own native frameworks and licenses.
office_destination = (
    bundle / "Contents/Resources/office/LibreOffice.app"
    if sys.platform == "darwin" and not args.console
    else resources / "office"
)
shutil.copytree(office, office_destination, dirs_exist_ok=True, symlinks=True)
if sys.platform == "darwin" and not args.console:
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(bundle)], check=True)
(work / "bundle-path.txt").write_text(str(bundle))
print(f"Built development bundle: {bundle}\nThis is not a signed/notarized public release.")
