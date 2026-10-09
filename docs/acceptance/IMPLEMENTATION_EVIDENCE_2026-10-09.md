# Local Implementation Evidence — 2026-10-09

## Scope and environment

The core product walk is open a development docs folder, sort/search it, and read implementation documents. This ledger records source and local macOS candidate evidence, **not a completed cross-platform release or owner acceptance**.

Machine: macOS 15.6.1, Apple Silicon. Python 3.12.13; Chromium through Playwright 1.64.0. Source is an uncommitted working tree based on `f305429`; [source hashes](evidence/2026-10-09/source-manifest.json) identify changed code and build inputs. Existing `AGENTS.md` was preserved (SHA-256 `cc92f0b01944532fae3cb14d45932f04b833923cf5dc5bc019cfcc04f758f6f4`). Prior changes were snapshotted before implementation and integrated without resetting the checkout.

## Checks performed

| Check | Result | Retained evidence |
|---|---|---|
| `python -m pytest -q --no-cov` | 276 passed; 13 warnings | [Python output](evidence/2026-10-09/pytest.txt) |
| `npm run test:e2e` | 14 passed in Chromium | [Browser output](evidence/2026-10-09/browser.txt) |
| New runtime/rendering/reader and runtime/format-test Ruff checks | Passed | [Ruff output](evidence/2026-10-09/targeted-ruff.txt) |
| Same targeted files, Black check | Passed; 19 files unchanged | [Black output](evidence/2026-10-09/targeted-black.txt) |
| `mypy docscope/` | FAILED: 404 errors in 57 files, including new code | [Type-check output](evidence/2026-10-09/mypy.txt) |
| Final dark reader contrast/diagram browser check | Passed after the light diagram canvas correction | [Focused browser output](evidence/2026-10-09/dark-reader.txt) |
| `git diff --check` | Passed | Local whitespace check; no runtime implication |
| Frozen macOS arm64 application | Passed readiness, folder/read/save/search, Office, lifecycle and backup checks | [Bundle report](evidence/2026-10-09/bundle-verification.json) |
| Final DMG checksum, copied-app signature and runtime | Passed after mounting read-only, copying into a temporary Applications folder, and detaching | [Copied-app report](evidence/2026-10-09/dmg-verification.json), [DMG output](evidence/2026-10-09/dmg-check.txt) |

The Python suite includes byte-preserving Unicode/CRLF saves, no-op mixed-newline saves, external-edit conflicts, permission/ENOSPC failures, source revocation and symlink boundaries, upload originals/range reads, scan errors, backup/restore, sorting before pagination, source-scoped search, unchanged-file reuse, rename identity, and folder preferences across runtime restart.

The format suite exercises all ten Office extensions through the pinned local converter, PDF scanned/locked/corrupt states, text families, spreadsheet stored values/formats/merges, CSV quoted multiline fields, image families, and SVG sanitization. These generated examples are not an independent visual fidelity reference suite.

## Browser and visual review

Browser tests cover immediate browsing, subfolders, filename/content search, Markdown tables/tasks/diagrams/math/local images, saved original bytes and conflicts, blocked remote content, supporting formats, narrow dark layout, sorting/filtering, and retained folder state. Requests in the Markdown offline test were checked for external loads.

The following screenshots were visually reviewed for readable layout. No automated pixel/reference fidelity claim is made.

- [Development-docs folder, Markdown filter and filename sorting](evidence/2026-10-09/development-docs-folder.png)
- [Markdown reader](evidence/2026-10-09/markdown-reader.png)
- [Narrow dark reader](evidence/2026-10-09/markdown-narrow-dark.png)
- [Local Office page preview](evidence/2026-10-09/office-Document.docx.png)

## Candidate artifact

`dist/DocScope-1.0.0-macOS-arm64-development.dmg` is a local development artifact, 450,662,912 bytes (about 429.8 MiB). SHA-256: `bbbd8387822f1256faecc7ed544754f233d01f7bbed8dd175c23e249602cdcbc`. See the [artifact manifest](evidence/2026-10-09/artifact.json).

The `.app` contains Python, offline UI/PDF assets, and LibreOffice 26.2.6. Verification uses a new disposable profile, unrelated working directory, and system-only PATH, then exercises a real Markdown source and DOCX conversion. This does not remove developer tools from the host, simulate a fresh OS, prove browser launch via Finder, or establish trusted distribution signing. The signature is ad-hoc; notarization and release signing remain open.

## Owner-reported folder regressions

The owner reported that adding a folder did not display its files, and choosing the main folder from the Folder menu after visiting a subfolder failed to restore the list. Fixes:

1. The selected subfolder now has a distinct Folder-menu value, so choosing its root triggers navigation.
2. Preferences loading/saving is nonessential to listing; an older backend returning 404 cannot prevent files from appearing.
3. Adding a folder selects it, clears the prior query/type filter, and lists its current filesystem contents without scanning.
4. Native builds refuse to replace an output directory containing a running app; `--output` allows a separate candidate. This prevents a running old backend from receiving newly replaced UI files.

Four additional browser regressions pass, including adding before a scan and operation without the preferences API. The tested UI bundle was published to the running local app and verified by HTTP SHA-256 equality. Its active backend was retained; quit/relaunch is still needed for all backend changes. Registered folders and source documents were preserved. No owner confirmation is implied by these technical checks.

## Remaining acceptance

Windows/Linux/Intel macOS native builds and installations have not run. Full mypy/lint cleanup, Windows/Linux converter isolation, Linux native library completeness, legacy-profile migration, upgrade/rollback and missing-original draft recovery, format fidelity/resource envelopes, accessibility/browser matrix, and A13 performance measurement remain open. See the [tracker](../../MILESTONE_STATUS.md) for the complete task ledger.

The owner began using their development docs folder and reported failed automatic listing and return-to-root navigation. The live folder API returned 432 items; the UI fixes are now served by that running application. Owner confirmation of the corrected flow remains pending. No source commit, push, remote deployment, or release publication occurred.
