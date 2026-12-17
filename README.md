# DocScope

Created by [Philip Regenie](https://crossformdev.com/about.html#philip-regenie), founder of [Crossform Systems](https://crossformdev.com/work.html).

DocScope opens your **development documentation folder** so you can sort, search, and read the plans, contracts, designs, trackers, and implementation notes created during your work. Markdown is the primary reading experience. Files stay in their original folders.

## Everyday workflow

1. Launch DocScope and choose **Open folder…**. Browse files and subfolders immediately.
2. Sort by filename, modification date, or file type. Select **Markdown** to focus on implementation documents.
3. Search **Filenames** immediately. Choose **Index folder for search** to search document contents, including subfolders. Reindex after external changes, or enable watching in **Sources & settings**.
4. Open a result in the reader, follow local links and images, and return to the same folder and filters. Folder preferences survive restart.
5. Use **Edit Markdown** when needed. Save updates the original with conflict checks; drafts preserve unsaved work. PDF, Office, images, and code remain read-only.

The reader renders Markdown tables, task lists, highlighted code, Mermaid diagrams, math, and outlines with local assets. PDF pages, Office page previews and spreadsheet grids, images, HTML, notebooks, and code support the documentation workflow.

## Install from source

Use Python 3.12, Node 22 or newer, and Git. Installation downloads dependencies and the converter; reading and search run locally afterward.

```bash
git clone https://github.com/pregenie/docscope.git
cd docscope
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci
npm run build
python scripts/fetch-office.py
python -m docscope
```

`fetch-office.py` verifies and extracts the pinned local converter without installing it system-wide. Build tools are development requirements; the desktop bundle contains its Python runtime and reader/converter assets. See [installation](INSTALLATION.md) for Windows commands and packaging.

## Current delivery status

The source application and a macOS Apple Silicon development bundle have been exercised locally. **The complete cross-platform release is not yet qualified.** Windows/Linux native installation, release signing, upgrade/migration recovery, remaining quality gates, and the owner walkthrough remain open. See the [completion tracker](MILESTONE_STATUS.md) for evidence and limitations; a working local bundle is not a signed public release.

## Contributor commands

```bash
python -m pytest
npm run test:e2e
```

Browser tests require `npx playwright install chromium` and the bundled converter. Tests use disposable profiles and fixtures. Application code is in `docscope/`; runtime/source ownership is in `runtime/`, adapters in `rendering/`, and canonical reader UI in `web/static/js/app.js` with shared renderers in `web/src/renderers.js`. Generated offline assets are built into `web/static/vendor/`.

Read [AGENTS.md](AGENTS.md), the [product contract](docs/contracts/PRODUCT_CONTRACT.md), [format contract](docs/contracts/FILE_FORMAT_CONTRACT.md), [detailed designs](docs/README.md), and [acceptance plan](docs/acceptance/RELEASE_ACCEPTANCE.md). Historical enterprise/deployment claims are preserved under [docs/history](docs/history/README.md), outside the current desktop completion evidence.

## License

[Apache License 2.0](LICENSE). Retain [NOTICE](NOTICE) and the earlier [MIT attribution](LICENSES/MIT-legacy.txt). Dependencies and LibreOffice retain their own terms; see [third-party notices](THIRD_PARTY_NOTICES.md). DocScope is an independent project, not an Apache Software Foundation project.

Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md), [security reporting](SECURITY.md), and the [GitHub preparation guide](GIT_INSTRUCTIONS.md). The owner-provided icon is integrated into the reader, browser tab, and native package assets; see [icon files and regeneration](packaging/icons/README.md).
