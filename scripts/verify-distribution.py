"""Check the notices and offline reader assets in a source/wheel release pair."""

import argparse
import tarfile
import zipfile
from email.parser import BytesParser
from pathlib import Path


def verify(directory: Path) -> None:
    """Reject incomplete distributions before release artifacts are published."""
    root = Path(__file__).resolve().parents[1]
    wheels = list(directory.glob("docscope-*.whl"))
    sources = list(directory.glob("docscope-*.tar.gz"))
    if len(wheels) != 1 or len(sources) != 1:
        raise ValueError("Use a directory containing exactly one DocScope wheel and source archive")
    notices = ("LICENSE", "NOTICE", "LICENSES/MIT-legacy.txt", "THIRD_PARTY_NOTICES.md")
    assets = (
        "index.html",
        "vendor/app.js",
        "vendor/pdf.worker.min.mjs",
        "vendor/THIRD_PARTY_LICENSES.txt",
        "vendor/dependency-manifest.json",
        "licenses/LICENSE",
        "licenses/NOTICE",
    )
    with zipfile.ZipFile(wheels[0]) as wheel:
        metadata_name = next(
            name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")
        )
        metadata = BytesParser().parsebytes(wheel.read(metadata_name))
        if metadata["License-Expression"] != "Apache-2.0":
            raise ValueError("Wheel metadata must declare Apache-2.0")
        dist_info = metadata_name.rsplit("/", 1)[0]
        for name in notices:
            if name not in metadata.get_all("License-File", []):
                raise ValueError(f"Missing License-File metadata: {name}")
            if wheel.read(f"{dist_info}/licenses/{name}") != (root / name).read_bytes():
                raise ValueError(f"Incorrect packaged notice: {name}")
        for name in assets:
            if not wheel.read(f"docscope/web/static/{name}"):
                raise ValueError(f"Empty reader asset: {name}")
    with tarfile.open(sources[0]) as source:
        prefix = source.getnames()[0].split("/")[0]
        for name in notices:
            entry = source.extractfile(f"{prefix}/{name}")
            if entry is None or entry.read() != (root / name).read_bytes():
                raise ValueError(f"Incorrect source notice: {name}")
        for name in ("package-lock.json", "scripts/build-ui.mjs", "CONTRIBUTING.md"):
            source.getmember(f"{prefix}/{name}")
    print("Verified Apache metadata, attribution, offline reader assets, and source build inputs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    verify(parser.parse_args().directory)
