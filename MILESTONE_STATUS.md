# DocScope Completion Tracker

Updated: 2026-10-09. **Core workflow implemented and locally tested; complete cross-platform release NOT accepted.**

## Product center

The owner’s original purpose is **open a development docs folder, sort/search it, and read implementation documents**, mostly Markdown. The folder is the entry point. Markdown editing, PDF/Office/image/code previews, imports, and administration support that purpose. No platform or required format has been removed from the [contract](docs/contracts/PRODUCT_CONTRACT.md).

## Verified implementation

- Immediate folder/subfolder browsing and recursive filename search without scanning. Sort by filename/date/type; filter Markdown; refresh from disk; retain folder, query, and sort in the profile across restart.
- Explicit content indexing with progress/errors/cancel/retry, source-scoped search, matching snippets, unchanged-file reuse, stable identity on same-filesystem rename, and optional watching. Indexing does not replace source modification dates.
- Offline Markdown reader with tables/tasks/code/Mermaid/math/local links and images, outline, typography, themes, and full-page editing. Original-byte saves enforce revision checks, preserve Unicode BOM/line endings, retain drafts/conflicts, and keep recovery copies.
- Preserved binary originals, local PDF page rendering, Office conversion and spreadsheet grids, image/SVG/TIFF handling, and text/code/HTML/notebook readers.
- Authenticated local runtime, profile locks, source grants, explicit configuration, local assets, backup/restore into a new profile, and native candidate build tooling.

## Evidence layers

The initial implementation evidence was collected in a working tree based on `f305429`, including preserved prior modifications. The GitHub check-in includes the application, Apache 2.0 licensing, and owner-supplied icon; Git history identifies the checked-out source revision. Source publication does not establish installer or release acceptance. Tests use disposable folders/profiles. Exact original local outputs are recorded in [implementation evidence](docs/acceptance/IMPLEMENTATION_EVIDENCE_2026-10-09.md).

| Layer | Current evidence | Limit |
|---|---|---|
| Python integration | Full suite plus format matrix; see evidence ledger for final count | Does not prove installers or visual fidelity |
| Browser workflow | 14 Chromium tests passed; folder/sort/filter/resume, search, Markdown saves/conflicts, offline rendering, narrow dark layout, PDF/Office | Safari/Edge/Firefox and assistive-technology walk not run |
| Format adapters | Generated fixtures cover text families, image families, PDF errors, and all ten required Office extensions | Independent visual reference corpus and large/adversarial envelope remain incomplete |
| macOS arm64 frozen runtime | Final DMG verified, app copied out and exercised without Python/Node on PATH; browse/read/save/search/Office/second launch/backup/restart | Same development machine; ad-hoc signature; no downloaded clean-machine acceptance |
| Windows/Linux/Intel macOS | Native build/installer scripts and manual CI workflow exist | Native jobs have not run here |
| Quality gates | New runtime/rendering/reader files pass targeted Ruff/Black | Repository-wide mypy fails: 402 errors in 57 files (2026-10-09 open-source preparation check), including new code; pre-check-in Black reports 46 files needing formatting and full Ruff reports 1,794 findings; cleanup remains open |
| Owner acceptance | Started; folder listing/navigation defects reported and repaired | Owner confirmation and the remaining reading walk are pending |

## Task ledger

`IMPLEMENTED` describes source behavior. `LOCAL PROOF` identifies observed tests. `PARTIAL` retains required gaps. None means platform release acceptance.

| ID | Deliverable | State / remaining work |
|---|---|---|
| DS-000 | Contracts/design/tracker | Updated to the owner’s development-docs workflow and current evidence |
| DS-010 | Unified runtime/dependencies/assets | IMPLEMENTED; local source/frozen startup proof; startup recovery UI and type-check gate remain |
| DS-015 | Native bundle and Office feasibility | LOCAL PROOF on macOS arm64; other targets open |
| DS-020 | Source picker/grants/profile | IMPLEMENTED; immediate browsing and saved preferences tested; legacy-profile migration open |
| DS-030 | Originals/identity/jobs/watcher | IMPLEMENTED; incremental/rename/error tests; large corpus, retention, and interruption qualification remain |
| DS-040 | Markdown rendering | IMPLEMENTED; browser fixtures and visual review; full MD01–MD06 reference corpus remains |
| DS-050 | Reader/navigation/accessibility | IMPLEMENTED outline/typography/themes/return path; dedicated find and full accessibility qualification remain |
| DS-060 | Markdown editing/saves/recovery | IMPLEMENTED with source-byte/conflict tests; missing-original recovery, legacy encoding choice, and complete crash matrix remain |
| DS-070 | PDF | IMPLEMENTED local pages/text/zoom; complete large/locked/scanned reference matrix and find/outline remain |
| DS-080 | Office | IMPLEMENTED local conversion/grid; all extensions exercised; independent fidelity, full number formats/legacy formula source and native isolation remain |
| DS-090 | Images | IMPLEMENTED previews/SVG/TIFF/animation; color-profile and complete visual reference checks remain |
| DS-100 | Text/data/code/HTML/notebooks | IMPLEMENTED inert previews and Unicode reads; explicit alternate-encoding workflow remains |
| DS-110 | Search/organization/export | Core folder/content search, sorting, snippets and freshness implemented; full annotation/export UI and legacy CLI reconciliation remain |
| DS-120 | Local security/worker limits | API/grant/session tests and macOS converter sandbox; Windows/Linux isolation, request-body caps and full negative corpus remain |
| DS-130 | Backup/recovery/upgrade | Verified backup/new-profile restore and save journals; staged restore, legacy migration and upgrade rollback remain |
| DS-140 | Installers/signing/lifecycle | macOS development candidate and multi-platform build definitions; release signing and clean-machine target matrix remain |
| DS-150 | Substantive fixtures/CI | Python/browser/format tests and native workflow added; full lint/type gates and native workflow execution remain |
| DS-160 | Performance/resource qualification | OPEN: no A13 latency or memory qualification claimed |
| DS-170 | Release docs/owner acceptance | Running/build instructions updated; owner walk and signed release remain open |
| DS-180 | Apache 2.0 open-source preparation | License/NOTICE, prior MIT attribution, contributor/security docs, safe configuration examples, source/wheel notice verification, and supplied icon integrated into the UI and native assets; source prepared for the authorized GitHub check-in; rebuilt public installers remain pending |

## Release acceptance ledger

| Groups | Current layer | Outstanding release evidence |
|---|---|---|
| A01–A02 | Source and local macOS frozen runtime | Clean install, downloaded signature, first-run/lifecycle on every target |
| A03–A05 | Python and Chromium folder/Markdown tests | Full fault/recovery corpus and owner docs-folder walk |
| A06–A09 | Source format fixtures and browser samples | Independent rendering references and all native targets |
| A10 | Source/browser core search and sorting | Full organization/export behavior and performance |
| A11 | Local boundary and malicious-content tests | Native Windows/Linux isolation and complete adversarial corpus |
| A12 | Backup/restore and restart tests | Legacy migrations, transactional upgrade/rollback and uninstall |
| A13 | NOT RUN | 30-sample timing/resource gates and 10,000-document collection |
| A14 | Narrow/theme screenshots and maintained instructions | Keyboard/screen-reader/browser matrix and owner acceptance |

Required targets remain macOS arm64/x86_64, Windows 11 x64, and Ubuntu 22.04/24.04 x64, as specified in the contract. Only the local macOS 15.6.1 arm64 development environment has runtime evidence here. Docker is installed but its daemon is unavailable; it has not provided Linux qualification. Platform signing credentials/builders have not been established.

## Open-source preparation

Apache 2.0 licensing and contributor materials are in place. The source archive and wheel pass notice/asset verification; 276 Python tests pass. See [open-source preparation evidence](docs/acceptance/OPEN_SOURCE_PREPARATION_2026-10-09.md). Existing installer evidence predates this licensing update: rebuild and qualify public binaries before publishing them. The owner-provided icon is integrated; the owner controls the GitHub commit/push. The icon follow-up produced `dist/icon-candidate/DocScope.app`: its bundled icon matches the supplied artwork export, the ad-hoc signature and CLI startup pass, and two Chromium layout/rendering checks pass with the new header icon. Windows/Linux native icon presentation remains unverified.

## Next release work

Preserve the core folder→sort/search→read interaction while closing the remaining source quality, recovery, and native isolation work. Then build and qualify exact signed candidates on all targets, retain hashes/screenshots/test outputs, and run the owner’s actual documentation-folder walkthrough. Do not infer completion from an installer file or passing test count.

The previous “100% production-ready” tracker remains [archived unchanged](docs/history/MILESTONE_STATUS_2026-10-09_LEGACY.md). `AGENTS.md` remains unchanged.
