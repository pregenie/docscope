# DocScope Completion Implementation Plan

Updated: 2026-10-09. Status: core source implementation and local macOS candidate available; release qualification open.

## Completion objective

Center the implementation on opening the owner’s development docs folder, sorting/searching it, and reading implementation documents. Deliver an application that installs and works on macOS, Windows and Linux without a development environment or additional document software. Markdown is the primary format and supports reading, editing, preview and safe source saves. Documentation, PDF, Office, images and code render readably; PDF/images have no editing requirement.

Authoritative requirements are the [product contract](docs/contracts/PRODUCT_CONTRACT.md) and [file format contract](docs/contracts/FILE_FORMAT_CONTRACT.md). Implementation follows the [runtime design](docs/design/INSTALLATION_AND_RUNTIME.md) and [document design](docs/design/DOCUMENT_PIPELINE_AND_READER.md). The [acceptance plan](docs/acceptance/RELEASE_ACCEPTANCE.md) defines A01–A14; the [tracker](MILESTONE_STATUS.md) owns progress and evidence.

The previous ten-milestone plan is [archived unchanged](docs/history/IMPLEMENTATION_PLAN_2026-10-09_LEGACY.md). Existing components are useful starting points, not proof of product completion. The tracker and implementation evidence distinguish delivered paths from remaining design requirements. The phases below describe required exits, not a claim that every item is still absent.

## Phase 1 — Establish a running application and packaging feasibility

Tasks: DS-010, DS-015, DS-020; begin DS-120 and DS-150.

- Reconcile actual package imports, runtime requirements, CLI entry points, static asset inclusion and startup error handling. Pin the supported build runtime/dependencies and isolate optional integrations.
- Consolidate configuration/profile paths; inject one runtime context into scanner, storage, search and API. Make tests use isolated data and remove import-time user-directory mutations.
- Build an early self-contained launcher on each target with local assets and the candidate Office converter. Exercise ordinary Markdown, PDF, DOCX, XLSX, PPTX and image fixtures offline. Resolve packaging/fidelity/isolated-conversion feasibility before promising the installer toolchain.
- Implement source selection/grants and local session boundaries. Preserve the current modified source files while integrating changes.

Exit: a reproducible development runtime, early three-platform bundle evidence, and a settled/pinned rendering toolchain. This is a feasibility gate, not release acceptance; failures remain visible in DS-015.

## Phase 2 — Preserve files and make scan/index work durable

Tasks: DS-030, DS-110 foundation, DS-130 foundation, DS-150.

- Add migrations for source identity/revisions, managed original bytes, extraction/preview/index states, durable jobs and save journals. Keep existing document IDs, annotations and records.
- Replace lossy binary upload decoding; use validated adapters and format detection. Separate original bytes, extracted search text and rendering artifacts.
- Implement queued scans, truthful progress, cancellation/retry, revision-safe indexing, watcher reconciliation and polling recovery. Source deletion/removal must not delete originals.
- Add fixture and integration tests for corruption, duplicate content, overlapping roots, external edits, interruption and permissions.

Exit: A03 passes in the integrated runtime; no regressions to existing data or source hashes. Final packaged-platform proof remains open.

## Phase 3 — Complete Markdown reading and editing

Tasks: DS-040, DS-050, DS-060, DS-120, DS-150.

- Replace the regex renderer with a pinned parser/extension/sanitizer pipeline. Package all diagram, math, font and syntax resources.
- Make immediate folder browsing, sorting, filename/content search, and retained folder state the main entry path. Build the dedicated reader route, outline, find, typography controls and relative-link/asset resolution. Qualify MD01–MD06 first because Markdown is the primary workload.
- Implement source/draft/preview separation, explicit save and Save As, strong revisions, permission checks, atomic replacement, recovery journals and conflict UI. Keep editing restricted to Markdown.
- Verify keyboard/zoom/contrast behavior, injection boundaries, external-editor conflicts and crash recovery using source-byte comparisons and screenshots.

Exit: A04 and A05 pass with DS-120 boundary checks, including a real original-file save followed by reopen/search. A rendered screenshot alone does not prove editing correctness.

## Phase 4 — Complete the required format matrix

Tasks: DS-070, DS-080, DS-090, DS-100, DS-110, DS-150.

- Implement PDF page rendering with text layer where available, read-only controls and scanned-page support.
- Finish Office page/slide conversion, spreadsheet grid plus chart/page preview, notes, warnings, and cached-value preservation. Prove every required extension offline without user-installed Office software.
- Add image orientation/color/transparency/animation/TIFF behavior and safe SVG handling.
- Finish text/code/structured/CSV/HTML/notebook adapters with isolated rendering, preserved encodings and no document execution.
- Verify search across extracted formats, preserved tags/categories, exact-ID export and correct disabled/absent actions. All exposed controls must perform real operations.

Exit: A06–A10 pass on the reference corpus. Unsupported/corrupt-file states are explicit; valid required files cannot pass through a generic fallback.

## Phase 5 — Qualify installation, durability and performance

Tasks: DS-120, DS-130, DS-140, DS-150, DS-160.

- Finish per-user installation, signed artifacts where required, launch/readiness/quit, source picker, upgrade/rollback, backup/restore and uninstall.
- Run every required platform against frozen artifacts without developer tools and with networking blocked. Test special paths, permissions, second launches, occupied ports and missing dependencies.
- Add CI lanes for native artifacts and browser/visual tests alongside pytest. Remove checks that accept failure for mandatory assets. Record source and artifact revisions separately.
- Measure the acceptance performance/resource envelope using the Markdown-heavy corpus; fix blockers or record an explicit contract change before release claims.

Exit: A01–A13 pass against the exact candidate with retained evidence. A container build or Ubuntu source test cannot stand in for macOS/Windows/Linux installation.

## Phase 6 — Owner acceptance and release readiness

Task: DS-170.

Update user-facing install/start/quit/update/backup/uninstall instructions with actual artifact names and measured limitations. Review all required formats visually, perform the owner walkthrough, and record A14. No release-complete state until all mandatory rows and platforms have evidence, with no open data-loss, unsafe-rendering, unreadable-file or clean-install blockers.

Publishing/signing credentials and any distribution actions are separate operational work; this documentation update does not build, sign, publish, commit, push or deploy the application.

## Working rules and regression control

Use existing component owners and keep changes scoped by tracker task. Current uncommitted code is concurrent work and must be reconciled before edits. Do not discard real records, linked originals, drafts, settings or annotations during migration. Each implementation change updates its tracker row with files, validation, remaining proof layers and defects.

Current source checks, after creating an isolated development environment, include `python -m pytest`, `ruff check .`, `black --check docscope tests`, and `mypy docscope/`. Browser/native harnesses and fixture paths in the acceptance document are planned work; do not claim they exist or pass until added and run. Historical `verify_milestone*.py` checks remain supporting diagnostics, never the release completion gate.
