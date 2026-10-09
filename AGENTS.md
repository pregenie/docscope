# Repository Guidelines

## Project Structure & Module Organization
DocScope scans, indexes, and searches documentation through a web UI, CLI, and FastAPI API. Application code lives in `docscope/`: `core/` holds shared configuration and models; `scanner/`, `storage/`, and `search/` implement document processing; `api/routers/` exposes endpoints; `cli/commands/` contains Click commands; `plugins/` and `features/` provide extensions. Browser assets are plain HTML, JavaScript, and CSS in `docscope/web/static/`. Tests live in `tests/`; deployment resources live in `scripts/`, `kubernetes/`, and the root Docker files. Several root-level package modules share names with subpackages; check imports before choosing an implementation to edit.

## Build, Test, and Development Commands
Use a virtual environment and Python 3.10–3.12, matching CI.

- `python3 -m venv .venv` and `source .venv/bin/activate`: create and activate the environment.
- `python -m pip install -r requirements-dev.txt`: install runtime and development dependencies.
- `python -m docscope`: start the application and open its browser UI.
- `python -m docscope serve --host 127.0.0.1 --port 8080 --reload`: run the development server with reload.
- `python -m pytest`: run the suite with coverage and missing-line reporting.
- `docker build -t docscope:local .`: build the container image.

## Coding Style & Naming Conventions
Use four-space indentation, Python `snake_case` functions/modules, and `PascalCase` classes. Add type hints and concise docstrings. Black and Ruff use a 100-character line limit; mypy disallows untyped definitions. Run `black --check docscope tests`, `ruff check .`, and `mypy docscope/`. CI also runs Flake8. Follow existing JavaScript `camelCase` methods and `PascalCase` classes.

## Testing Guidelines
Use pytest, pytest-asyncio, and pytest-cov. Name files `test_*.py` and functions `test_*`; use fixtures and temporary paths for isolated documents, databases, and indexes. API tests use FastAPI's `TestClient`. Run focused checks with `python -m pytest tests/test_scanner.py`. Add regression coverage for behavior changes. Coverage is reported, but no minimum percentage is configured.

## Commit & Pull Request Guidelines
Recent commits use imperative subjects such as “Fix document scanning to only scan specified file formats.” `GIT_INSTRUCTIONS.md` recommends Conventional Commits, e.g. `fix(scanner): respect selected formats`. Keep commits focused. PRs should explain behavior changes, link relevant issues, report validation, and include screenshots for UI changes. Update documentation when commands or configuration change.

## Security & Configuration
Configure scanning and storage through `.docscope.yaml`. Keep credentials, scanned private documents, databases, and generated indexes out of commits. Use disposable storage for testing.
