# DocScope Installation and Startup

Updated: 2026-10-09. The primary workflow is **open a development docs folder → sort/search → read**. Markdown editing and other formats support that workflow.

## Local macOS development candidate

The build produces `dist/DocScope.app` and an Apple Silicon development DMG. The app contains Python, offline browser assets, and the pinned LibreOffice converter. This candidate is ad-hoc signed for development; it is **not a notarized public release**. Do not disable operating-system protections to install it.

Frozen-bundle verification launches with a fresh profile, an unrelated working directory, and a system-only PATH. It checks folder browsing, Markdown reading/saving, search, Office conversion, second-launch handling, backup, quit, and persistence. This is local runtime evidence, not clean-machine/downloaded-installer acceptance.

Windows, Intel macOS, and Linux build definitions exist, but their native installation and qualification have not run here. The [tracker](MILESTONE_STATUS.md) records the remaining release gates.

## Start after setup

After completing the setup below, run from the repository on macOS/Linux:

```bash
.venv/bin/python -m docscope
```

The launcher selects an available loopback port and opens the browser after readiness. Select **Open folder…**, use **Browse…** or paste your docs-folder path, and confirm. Reading and filename searches work before a scan. Choose **Index folder for search** for content search. Sorting, filtering, and folder location are remembered.

## Fresh developer setup

Clone `https://github.com/pregenie/docscope.git` and change into the `docscope` directory first. Python 3.12, Node 22 or newer, and Git are build prerequisites. End users of a qualified desktop bundle will not need them.

### macOS/Linux

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci
npm run build
python scripts/fetch-office.py
python -m docscope
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
npm ci
npm run build
.\.venv\Scripts\python.exe scripts/fetch-office.py
.\.venv\Scripts\python.exe -m docscope
```

Office fixtures and previews require the downloaded converter. Its archive hash is checked against `packaging/office-lock.json`. The regular reading UI uses no CDN or remote conversion.

## Profiles and lifecycle

`DOCSCOPE_PROFILE` selects an isolated profile for development. Default paths are platformdirs' per-user data directories: `~/Library/Application Support/DocScope` on macOS, `%LOCALAPPDATA%\DocScope` on Windows, and normally `~/.local/share/DocScope` on Linux. Config, catalog, drafts, recovery copies, imports, cache, and backups live there, outside the app and source folder.

Use **Sources & settings → Quit DocScope**, or Ctrl+C for terminal launches. A second launch opens the existing profile's instance. CLI maintenance requires quitting that instance first. `python -m docscope start --no-browser` prints a one-use connection URL; treat it as private. `serve --host 127.0.0.1 --port 8080` requests a specific port, with conflict fallback. `--reload` does not enable automatic reload; restart after source changes.

Backups preserve the catalog, preferences, imports, and drafts. **Referenced source documents are not copied**; back those up separately. Restore only into a new empty profile using `python -m docscope db restore --help`. Legacy `~/.docscope` migration and upgrade rollback remain unqualified; do not delete existing data to resolve startup problems.

## Build and verify a native candidate

Build on the target operating system after installing the locked dependencies and building the UI:

```bash
python scripts/fetch-office.py
python scripts/build-desktop.py
python scripts/verify-bundle.py
python scripts/package-desktop.py
```

Artifacts and SHA-256 manifests are written under `dist/`. Builds refuse to overwrite a running app; quit it first or use `build-desktop.py --output .build/new-candidate` to build elsewhere. `.github/workflows/desktop.yml` describes native candidate jobs; it has not been run in this work. Signing/notarization, Windows/Linux isolation, Linux shared-library completeness, clean-machine upgrade/install/uninstall, and browser/owner acceptance still gate release. Docker and Kubernetes are separate deployment paths and have not been qualified by this desktop work.

## Distribution notices and artwork

New source, wheel, and desktop builds include the Apache 2.0 license and retained attribution. Rebuild earlier development candidates before publishing them under this license. Preserve the dependency notices described in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Native builds automatically use the owner-provided platform icon when present; `build-desktop.py --icon PATH` overrides it. See [icon formats and paths](packaging/icons/README.md). The supplied icon is included in the header, browser tab, and native icon exports. Rebuild existing app bundles to adopt it.
