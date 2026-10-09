# Contributing to DocScope

DocScope helps developers open a documentation folder, sort/search it, and read implementation documents. Prioritize this workflow and Markdown readability when proposing changes. See [README.md](README.md), [AGENTS.md](AGENTS.md), and the [completion tracker](MILESTONE_STATUS.md).

## Development setup

Use Python 3.12 and Node 22 or newer:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
npm ci
npm run build
python scripts/fetch-office.py
python -m docscope
```

Windows commands and profile locations are in [INSTALLATION.md](INSTALLATION.md). Use a disposable `DOCSCOPE_PROFILE` and synthetic documents when testing saves or recovery. Never add a private documentation collection or application profile to the repository.

## Checks

```bash
python -m pytest
npx playwright install chromium
npm run test:e2e
black --check docscope tests
ruff check .
mypy docscope/
```

The full Office/browser matrix requires the pinned converter. Fast source CI may skip converter fixtures when the vendor runtime is absent; native candidate jobs cover packaging separately. Repository-wide lint/type cleanup remains tracked work: report failures accurately rather than hiding them or claiming release readiness.

## Pull requests

- Explain the problem and resulting user behavior; link an issue where relevant.
- Keep changes focused and preserve source files, drafts, annotations, and concurrent edits.
- Add a regression test for changed behavior. Include before/after screenshots for visible UI changes and the commands/results you ran.
- Update documentation and the tracker when behavior, installation, or support claims change.
- Use concise imperative commits; Conventional Commits such as `fix(reader): restore the parent folder list` are welcome.

Submit changes through a branch and pull request. Do not include credentials, local environment files, build outputs, downloaded runtimes, or real user documents. See [SECURITY.md](SECURITY.md) for private vulnerability reports.

## Licensing and artwork

Contributions intentionally submitted for inclusion are provided under Apache License 2.0 unless explicitly stated otherwise, as described in [LICENSE](LICENSE). Retain copyright and dependency attribution notices. Only contribute material you have permission to share under its stated terms.

The application icon was supplied by the project owner. Preserve its original PNG and use the documented exports; see [packaging/icons/README.md](packaging/icons/README.md) for regeneration and integration paths.

Be respectful, discuss the work rather than the contributor, and provide reproducible examples without private data.
