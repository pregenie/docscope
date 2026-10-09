# Installation and Local Runtime Detailed Design

Status: source runtime and local macOS development bundle implemented; release qualification remains open. Updated: 2026-10-09. Contracts: C01–C03, C09–C12, C14. Acceptance: A01–A03, A11–A14.

## Implemented runtime and remaining gaps

`python -m docscope`, the console entry point, and `packaging/entry.py` use `runtime/launcher.py`. Launch retains a loopback socket, waits for readiness, and authenticates an existing profile instance before opening its browser. `runtime/context.py` supplies one profile, SQLite catalog, state store, search writer lock, job executor, document service, and source watcher to the API. Startup no longer depends on an arbitrary working directory or a fixed browser delay.

The current build uses Python 3.12, PyInstaller, an offline esbuild bundle, and hash-pinned LibreOffice 26.2.6. `scripts/build-desktop.py`, `verify-bundle.py`, and `package-desktop.py` build and exercise native candidates. macOS arm64 frozen-runtime verification has run locally; Windows, Linux, and Intel macOS have not. The app is not release-signed/notarized.

Source session/CSRF/Host/Origin checks, source grants, bounded reads, parser subprocess timeouts, Markdown recovery journals, and verified profile backups are implemented. macOS Office conversion uses a restrictive native sandbox. Windows/Linux native converter isolation, Linux dependency completeness, prior-profile migration, transactional upgrade rollback, and clean-machine lifecycle evidence remain open. Current paths put cache and logs inside the profile; separate OS cache roots below remain a design target.

## Packaging decision and early feasibility gate

Keep the existing FastAPI application and browser UI. Package a native launcher and local service using a self-contained Python bundle; use PyInstaller one-folder mode as the initial implementation candidate. PyInstaller bundles the interpreter and dependencies and requires platform-native builds; do not assume a macOS build produces Windows/Linux artifacts. [PyInstaller manual](https://pyinstaller.org/en/stable/).

Start with a pinned Python 3.12 runtime candidate. DS-010/DS-015 must verify all dependencies, frozen imports, browser launch, PDF assets, fonts, and the Office conversion runtime on every target before locking the release toolchain. Record exact versions, hashes, licenses/notices, and native libraries in an artifact manifest. Python/JS build tools are developer dependencies only.

Use a locally bundled LibreOffice conversion runtime as the initial Office page/slide conversion candidate. Headless conversion is an available interface; it is not a security sandbox or proof of faithful rendering. A short feasibility implementation must prove packaging, macros/external-link isolation, spreadsheet cached-value preservation, fonts, and reference fidelity for every platform. [LibreOffice command-line documentation](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html).

If bundling or fidelity fails, keep DS-015/DS-080 open and evaluate another local engine. Do not convert Office support into a separate user installation, network service, or deferred feature without a contract change. Installer size is an explicit tradeoff in favor of complete offline operation.

| Target | Build and installation behavior |
|---|---|
| macOS arm64/x86_64 | Build on compatible macOS runners. Bundle helpers and resources inside the app; sign nested binaries, notarize and staple the distributable. Install in a user-writable Applications location when necessary. Verify first launch of the downloaded/quarantined artifact. |
| Windows x64 | Build on Windows. Per-user signed installer under LocalAppData, Start menu entry, repair/uninstall, and optional CLI shortcut. No administrator access for normal installation/use. Test spaces and non-ASCII account names. |
| Linux x64 | Build against the oldest qualified distribution baseline. Ship a per-user bundle and graphical installer with a desktop entry under the user profile. Include required user-space runtime libraries; document baseline system/browser facilities. Do not require root, FUSE, or a package-manager command for the reference install. |

Linux artifact checksums/signatures, Windows signatures, and macOS signing/notarization are release evidence. Do not ask users to disable OS protections. Test user cancellation, interrupted install, insufficient space, and update over a prior installation. Docker remains an optional deployment mode and does not satisfy A01.

## Component ownership

These runtime/build owners now exist. Migration and release qualification responsibilities remain open where noted in the tracker.

| Owner | Responsibility |
|---|---|
| `docscope/runtime/launcher.py` | Launch lifecycle, readiness, second-instance handling, browser handoff and Quit |
| `docscope/runtime/paths.py` | OS paths, profile identity, restrictive directories and migrations from legacy locations |
| `docscope/runtime/context.py` | Validated immutable configuration injected into API, scanner, storage, index and jobs |
| `docscope/runtime/session.py` | Local bootstrap/session, origin/host validation and CSRF protection |
| `docscope/core/config.py` | Shared schema/defaults; explicit loading without import-time mutation |
| `docscope/api/app.py`, `dependencies.py` | App factory/lifespan and dependency injection; no separate hidden config owner |
| `packaging/`, `scripts/` | Native bundle specs, platform installers, artifact verification and manifests |

`python -m docscope`, the installed launcher, and the CLI entry point must invoke the same runtime context. Resolve duplicate flat modules/subpackages by checking imports and preserving compatibility adapters where needed; do not maintain parallel implementations. Baseline local operation uses one API process, SQLite and one serialized search writer. Converters run in bounded child processes. Redis/PostgreSQL/Kubernetes are unnecessary for this mode.

## Data layout and configuration

| OS | Persistent data/config root | Cache |
|---|---|---|
| macOS | `~/Library/Application Support/DocScope/` | `~/Library/Caches/DocScope/` |
| Windows | `%LOCALAPPDATA%\DocScope\` | `%LOCALAPPDATA%\DocScope\Cache\` |
| Linux | `$XDG_DATA_HOME/docscope` and `$XDG_CONFIG_HOME/docscope`, with standard user-directory fallbacks | `$XDG_CACHE_HOME/docscope`, fallback `~/.cache/docscope` |

Persistent data contains catalog SQLite, source-root grants, imported originals, save journals/recovery versions, drafts and backups. Derived previews/indexes are rebuildable and tagged by schema/renderer revision. Logs and session files use restricted per-user storage; never write user data into the signed app bundle, checkout, current working directory, or OS temporary directory as the permanent store.

Packaged defaults are read-only. Precedence: explicit launch flags > supported environment variables > profile configuration > defaults. Packaged launch must not discover configuration/plugins in an arbitrary working directory. Source-checkout CLI may accept explicit `--config`. Validate paths, permissions and schema before starting workers; show repairable diagnostics instead of falling back silently to a different database.

On first discovery of legacy `~/.docscope`, offer an explicit import with a backup and summary. Never merge two databases blindly. Preserve source paths, identities, tags/categories and original files; document any unavoidable remapping. SQLite is authoritative for metadata; the filesystem is authoritative for source bytes; search and previews are derived.

## Launch and shutdown sequence

1. Resolve profile and resources; verify write permissions and the manifest's required runtime assets.
2. Acquire the per-user/profile instance lock. Authenticate an existing instance before opening its UI; stale PID/port files are not proof of a running DocScope process.
3. Back up before schema migration; migrate transactionally; initialize storage and recover interrupted save/index jobs.
4. Bind a loopback socket, trying the preferred port then an available port. Keep the bound socket through startup to avoid a probe/rebind race. One resolved origin feeds HTTP and WebSocket URLs.
5. Generate a one-time bootstrap secret; start the API and job workers with the same context. Readiness requires database, assets, session handling, and essential renderer capabilities.
6. Launch the browser only after readiness. Pass bootstrap material in a fragment, exchange it once for a restricted session cookie, then remove it from browser history. Never log the token. Readiness failure opens a local diagnostic window with Retry and Copy diagnostics; do not open a broken page or report success.
7. Display the welcome document and folder picker; no destructive sample-data setup. Relaunch reopens the prior profile without duplicating workers.
8. Quit stops intake, flushes drafts, safely finishes/aborts save critical sections, checkpoints job state, closes index/database, terminates owned helper processes, and releases the lock. Closing a browser tab alone need not kill the service; provide a visible Quit action.

The native directory picker returns a short-lived selection grant consumed by source registration. Browsing in a dialog is not permission for background indexing. A browser-supplied arbitrary path must not be sufficient to read the whole filesystem. Provide a keyboard-accessible path selection alternative governed by the same explicit grant flow.

## Local security and resource handling

Binding loopback alone is insufficient. Validate Host and Origin against the current origin; reject cross-origin CORS requests, DNS-rebinding hosts, unauthenticated APIs and WebSockets. Require a per-session credential for reads as well as writes, plus CSRF checks for mutations. Restrict cookies to the local app with HttpOnly/SameSite controls; keep session material out of source-rendering contexts.

Use opaque document/asset IDs. At every read or write, resolve the registered root, relative path, canonical target and current identity; prevent traversal, encoded traversal, symlink/junction escapes, cross-drive/UNC surprises and permission escalation. Source directories are read-only grants by default; an explicit Markdown save/Save As receives a bounded write authorization. Disallow execution of uploaded/scanned code, HTML scripts, Office macros and plugins found inside source folders.

Converters receive only job input and scratch output. Launch with argument arrays, a dedicated disposable profile, minimal environment, no interactive prompts, no macro execution/external refresh, and time/memory/output limits. OS isolation must prevent unauthorized filesystem/network access; `--headless` alone does not qualify. Prove this with hostile fixtures. Kill the full owned process tree on cancel/timeout. Default concurrency is two ingestion workers and one heavy converter; tune after measured qualification.

All JS, CSS, PDF workers/CMaps, syntax definitions, math/diagram assets and fonts ship locally. Remote images/styles in documents are blocked by default with a visible explanation; following an explicit external hyperlink is a separate user action. Never use remote document conversion as an invisible fallback.

## Upgrade, backup and recovery

Use versioned schema migrations and a pre-upgrade snapshot of persistent data. Restore databases from consistent SQLite backups, not live-file copies without coordination. Drafts, originals, settings and recovery versions are included; indexes/previews may be rebuilt. An application backup covers managed imports, not linked source folders: show that distinction and optionally offer a separate source-inclusive export.

An update stages/verifies the new runtime separately, stops the old process, snapshots, migrates and checks readiness before confirming success. On failure retain both the old runtime and compatible snapshot; do not launch old code against a newer schema. First-release testing needs a documented previous-schema fixture even if no earlier native release exists. Uninstall removes binaries/shortcuts by default and offers separate explicit data removal; it never deletes linked sources.

Record build revision, runtime versions, effective nonsecret paths, readiness checks and redacted diagnostics in the About/diagnostics screen. Recovery instructions must work without repository tools.

## Implementation order and qualification

DS-010 and DS-015 first establish a working runtime and an early three-platform bundle. DS-020 adds source grants/profile migration. DS-120 owns local security and DS-130 owns recovery; both must be integrated before release packaging DS-140. Subsequent packaging runs test the exact candidate without developer tools, Python, Office, LibreOffice, internet, or a source checkout.

Required evidence and failure cases are specified in [A01, A02, A11 and A12](../acceptance/RELEASE_ACCEPTANCE.md). Any developer setup step left in the end-user installation path fails C01.

## Open-source distribution and icon inputs

DocScope source uses Apache License 2.0. Preserve the project `LICENSE` and `NOTICE`, the retained MIT notice, and dependency terms. Python distributions declare SPDX licensing and include license files; `scripts/verify-distribution.py` checks the built source/wheel pair. The desktop builder includes project notices and dependency inventories. `npm run build` collects notices from the browser dependency graph and copies project notices with offline assets. See [third-party notices](../../THIRD_PARTY_NOTICES.md) for converter distribution obligations.

The owner-supplied PNG is preserved in `packaging/icons/docscope-source.png`, with generated native and browser exports. Platform builds discover `packaging/icons/docscope.icns`, `.ico`, or `.png`; an explicit `--icon` selects another file. Linux menu integration and Windows installer branding use the supplied assets. The browser uses PNG/ICO favicons and the header uses the supplied PNG; the original placeholder has been removed. See [icon inputs](../../packaging/icons/README.md).

Contributor CI runs tests, package checks, and a separate type check with read-only repository permissions. Native builds are manually triggered development candidates. Neither workflow publishes a release. Public source availability does not establish signed-installer or clean-machine acceptance.
