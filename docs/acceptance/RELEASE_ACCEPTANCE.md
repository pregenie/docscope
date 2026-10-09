# Release Acceptance and Evidence Plan

Status: specification only; no acceptance groups have passed. Updated: 2026-10-09.

This plan verifies the [product contract](../contracts/PRODUCT_CONTRACT.md), [format contract](../contracts/FILE_FORMAT_CONTRACT.md), [runtime design](../design/INSTALLATION_AND_RUNTIME.md), and [document design](../design/DOCUMENT_PIPELINE_AND_READER.md). The [tracker](../../MILESTONE_STATUS.md) is the execution record.

## Primary owner acceptance walk

Use the owner's development docs folder, without importing a duplicate collection. Open it, browse subfolders before a scan, sort by actual file modification time and filename, filter Markdown, search filenames, index/search document contents, read an implementation plan and tracker, follow a local link, and return to the same list. Restart and verify folder/sort preferences. Then verify a deliberate Markdown edit/save separately. This is the central A03/A04/A05/A10/A14 walk; supporting-format and platform checks remain required. Automated fixture success does not substitute for the owner's acceptance.

## Evidence levels and test environments

Keep five distinct results: source/unit checks, integrated runtime, installed artifact, visual/file correctness, and owner acceptance. Passing an earlier level does not imply the others. Test actual packaged artifacts on clean machines without a source checkout, Python, Node, Docker, Microsoft Office, LibreOffice, development libraries or cached application data. Use a standard user and block network access after artifact acquisition.

| Required qualification | Browser coverage | Evidence needed |
|---|---|---|
| macOS arm64 and x86_64 on the contract OS matrix | Safari plus Chromium | Downloaded app installation, launch, required corpus, edit/save, upgrade and quit |
| Windows 11 x64 | Edge plus Firefox | Signed per-user install, paths/locks, required corpus, edit/save, upgrade and uninstall |
| Ubuntu 22.04 and 24.04 x64 | Firefox plus Chromium | Graphical per-user install, permissions/fonts, required corpus, edit/save, upgrade and uninstall |

Pin exact OS/browser versions in the candidate manifest. Browser-engine automation on one developer machine does not replace native-platform evidence. No platform may be silently marked not applicable. Unit and API tests run with isolated temporary profiles; tests must not touch the user's actual source folders or `~/.docscope` data.

## Fixture corpus

Create a redistributable, synthetic corpus under proposed `tests/fixtures/acceptance/`, with a manifest recording fixture ID, format ID, SHA-256, size, expected text, page/sheet/slide/image counts, expected warnings, and reference screenshots. These paths are planned deliverables, not an assertion that fixtures already exist.

Every extension in F01–F12 requires a valid positive fixture; uppercase extensions and misleading extension/signature pairs are additional cases. Render at least one representative of every family in both themes on every platform. Markdown must constitute at least 70% of the browsing/performance corpus, reflecting expected real usage.

| Fixture group | Mandatory cases |
|---|---|
| MD-CORE | H1–H6, nested lists, blockquotes, emphasis, escaping, hard/soft breaks, links, local images, fenced/inline code and thematic rules |
| MD-EXT | GFM tables/tasks/strikethrough/autolinks, front matter, footnotes, Mermaid flow/sequence diagrams, inline/display math, safe HTML/details |
| MD-PATH | Duplicate/non-ASCII headings, nested relative links, percent encoding, spaces, case differences, missing image, blocked external image, out-of-root/symlink link |
| MD-SAVE | UTF-8/BOM, UTF-16 with BOM, LF/CRLF, no final newline, Unicode, read-only file, external modification/rename/deletion, two editors, disk-full and interrupted-save cases |
| PDF | Digital text, scanned/image-only, multipage, rotated/cropped pages, embedded/nonembedded fonts, large page count, locked and corrupt files |
| OFFICE-DOC | All F09 extensions; nested lists, footnotes, table across pages, embedded images, non-Latin text, font substitution and unsupported object warning |
| OFFICE-SHEET | All F10 extensions; multiple sheets, numeric/date/currency formatting, merged cells, hidden rows/sheets indicated, chart, cached formula, missing cached result, stale cache, external reference and macro attempts |
| OFFICE-SLIDE | All F11 extensions; text, image, table/chart, speaker notes, font fallback, wide/standard aspect ratio and slide order |
| IMAGE | Every F12 extension; EXIF orientation, transparency, ICC profile, high-resolution image, animated GIF/WebP, multipage TIFF and hostile SVG |
| TEXT-DATA-CODE | Every F02/F04–F06 extension; quotes/multiline CSV, JSONL errors, invalid XML/YAML, large code, unknown lexer, bidirectional/non-ASCII text and encoding errors |
| HTML-NOTEBOOK | Safe complex HTML/local CSS and image; stored notebook text/table/image output; disabled scripts/forms/widgets, malformed notebook |
| HOSTILE-LIMIT | HTML/Markdown/SVG injection, traversal and encoded paths, symlink/junction escapes, XML entity expansion, zip/container bomb, converter hang/crash, disallowed network calls and oversized input |

Large cases exercise the exact minimum envelope in the format contract, including lazy navigation to the final page/row. Include just-over-limit cases that must terminate with `too_large`. Use a licensed/reference application or independently reviewed reference render for Office/PDF expectations; do not bless screenshots generated by the converter under test as their own proof.

## Acceptance groups

### A01 — Clean installation and offline first use

Install the exact distributed artifact on every target. Verify signatures/manifest, normal launch, working welcome Markdown, folder selection, scan, search and every required renderer without additional installations or network requests. Test offline startup and absent optional services. Record installer size and install duration; capture first-use screens and package logs. An archive that requires developer setup fails.

### A02 — Runtime lifecycle and effective configuration

Launch from an arbitrary working directory, a shortcut, and a path with spaces/non-ASCII characters. Occupy the preferred port; verify one working origin and WebSocket connection. Test second launch, stale lock/PID, read-only install directory, permission-denied profile, missing packaged assets, startup failure, Quit, restart, and legacy profile import. Assert no profile data is silently moved to a temporary directory and readiness precedes browser handoff.

### A03 — Scan, identity, jobs and refresh

Scan the corpus twice: stable IDs, no duplicate canonical files, no lost tags/categories, deterministic counts and errors. Test format filters, ignore patterns, overlapping roots, incremental changes, rename/delete, offline source, cancellation, service restart and watcher reconciliation. Disconnect WebSockets; polling must recover authoritative state. Source SHA-256 values remain unchanged. A newer revision must win over a delayed older worker.

### A04 — Markdown rendering and reading

Exercise all MD01–MD06 fixtures through installed-app navigation, not just parser output. Assert semantic DOM structure, heading/outline targets, table cells, list nesting, code copy bytes and local asset/link resolution. Inspect screenshots at desktop and narrow widths, both themes and 200% zoom. Valid tables/diagrams/math must render; a raw-source fallback is a failure. Check document find, long-document navigation and restoration of collection state.

### A05 — Markdown editing, source integrity and recovery

Edit, preview and explicitly save a real fixture file; reopen the original bytes and compare expected content, encoding/BOM/newlines/permissions. Verify no-op save byte equality and that typing only updates drafts. Confirm read-only handling and disabled PDF/image/Office/code edit controls.

Exercise two tabs, an external editor, Save As, missing precondition, changed symlink/junction, dirty navigation, close/restart and source removal. Each conflict must preserve draft/current source and reject silent overwrite. Inject interruption before staging, before replacement, after replacement but before catalog commit, and during index update. Recover journals deterministically; a successful source save plus indexing failure must show that distinction. Verify source/search/preview converge on the saved revision without another write.

### A06 — PDF reading

Compare page count/order, representative first/middle/last pages, fonts, images, clipping and rotation. Verify fit/zoom, selection/find where text exists, thumbnails, download byte equality and print. Scanned PDFs remain fully viewable with an honest text-search limitation. Locked/corrupt/over-limit documents have explicit states and cannot crash other readers. No annotation/edit tooling or document-script execution.

### A07 — Office reading

For every F09–F11 extension, verify all expected text and visual objects, page/slide/sheet order, sheet tabs, stored speaker notes and readable layout against independent references. Inspect first/middle/last pages/slides and wide/merged/long cells. Formulas, cached values and missing-result warnings must match original stored data, including stale-cache fixtures. Confirm no macros, external link refresh or unauthorized filesystem/network reads. Correct source hashes before/after conversion are mandatory. External application handoff is not a passing preview.

### A08 — Image reading

Verify every F12 format, orientation, transparency, colors, zoom/pan/fit, animation pause and TIFF pages against reference images. Check original-download byte equality and absence of save/edit controls. Hostile SVG cannot execute scripts or reach application APIs; oversized/decompression cases cannot hang the app.

### A09 — Text, structured data, HTML, code and notebooks

Verify exact text/encoding, quoted CSV/TSV cells, formatted/source views, syntax highlighting and complete access to long content. Test safe HTML layout/local assets in an isolated frame; notebook stored output is readable without execution. Invalid syntax remains readable with a useful location/error; invalid encodings are not silently dropped. Unsupported types show an honest fallback rather than false success.

### A10 — Search, organization and exports

Index a known mixed corpus; assert phrase/Boolean/field/filter results, pagination totals and stable document IDs. Search text from PDF and Office and filename/metadata of images. Image-only PDFs must not claim OCR coverage. Edit Markdown and externally modify another file; verify results reflect committed revisions. Preserve tags/categories across rescans/restart. Export two identically titled documents separately by ID; compare selected content/revision. All visible buttons perform documented behavior or are absent.

### A11 — Local boundary and untrusted content

Reject missing/expired session credentials, cross-origin requests, forged Host/Origin, CSRF, unauthorized WebSockets, arbitrary path requests, cross-root asset IDs and encoded traversal. Test symlinks/junctions both at load and save. Active HTML/Markdown/SVG/notebook/Office content must not execute, fetch remote resources or read ungranted local files. Negative assertions include absence of network/file side effects, not just response codes. Verify sandbox/worker timeouts, decompression/memory limits, cancellation and redacted logs.

### A12 — Persistence, backup, upgrade and uninstall

Restart with indexed data, settings, tags, imports, linked sources and unsaved drafts; verify all are recoverable. Upgrade from a versioned prior-schema fixture and back up/restore into a separate profile. Inject migration/launch failure and demonstrate rollback to the old runtime with compatible data. Application backup clearly identifies linked originals it does not include. Default uninstall retains user data and never deletes linked sources. Reinstall recovers retained data. Cache deletion must not delete originals or drafts.

### A13 — Performance and resource limits

Use the contract baseline machine and record CPU, memory, disk, OS, browser, corpus hash, cold/warm state and sample count. Required initial gates:

| Scenario | Gate |
|---|---|
| Normal launch | Usable local welcome/library within 10 seconds, excluding installation and explicit migration |
| Markdown reader | First useful content within 2 seconds for a 1 MiB document; all remaining content accessible |
| Markdown edit preview | p95 preview update within 250 ms for a 256 KiB fixture; typing remains responsive |
| Search | p95 backend query at most 100 ms over 10,000 text documents; visible results at most 500 ms after submission |
| PDF | First page within 5 seconds for a 20 MiB/100-page fixture; later pages lazy-load |
| Office | First useful preview within 15 seconds for ordinary 5 MiB reference files; progress visible within 1 second; bounded conversion timeout at 60 seconds for ordinary fixtures |
| Save freshness | Source-save result within 2 seconds for 1 MiB Markdown; index/preview freshness within 5 seconds without competing jobs |
| Responsiveness | Cancel/action acknowledgment within 1 second during background work; no unbounded main-thread rendering |
| Memory | Aggregate app/browser/worker peak within 4 GiB on the baseline ordinary corpus; within 6 GiB for envelope fixtures; recovery without a full-app crash |

Collect at least 30 samples per latency gate; separately qualify cold launch and cold previews. Large envelope files may exceed ordinary-preview time budgets but must make progress, support cancellation, and remain fully accessible within declared bounded job budgets. Publish indexing throughput by format and scan duration; the historical 1,000 documents/second claim remains an unverified aspiration, not a result. The former 99.9% uptime/1,000-user claims do not describe this local desktop release.

### A14 — Accessibility, release documentation and owner walkthrough

Perform keyboard-only navigation, focus order/return, 200% zoom, narrow viewport, contrast checks and screen-reader spot checks with VoiceOver/NVDA and the qualified Linux accessibility stack. Review headings, lists, tables, code, diagrams and original document colors. Automated scans support but do not replace visual/manual checks.

Ship accurate install/start/quit/update/backup/uninstall instructions, supported formats/limits, known warnings and diagnostics. The owner walks the installed product: install, choose a folder containing mostly Markdown, search/read, follow links/images, edit/save/reopen, inspect PDF/Office/image/code, restart and verify persistence. Record the artifact/platform and acceptance or remaining defects. No critical data-loss, unsafe-content, unreadable-required-file, or clean-install failure may remain open.

## Test implementation and evidence records

Extend pytest/API tests with real assertions and isolated profiles; remove permissive checks accepting 404 for required assets. Add frontend parser/component tests and browser end-to-end/visual tests using a pinned harness such as Playwright. Add frozen-artifact/native installer jobs; the current Ubuntu-only Python CI is insufficient. Each format adapter needs positive, malformed, oversized and resource-access tests. Overall Python coverage target is at least 80%; coverage does not substitute for assertions or native/visual proof.

Proposed evidence destination: `docs/evidence/<candidate>/`. Keep a small tracked index/manifest and links to larger retained CI artifacts. Do not commit private user documents, tokens or machine secrets. For each A-group record:

```text
candidate / source commit / artifact SHA-256:
OS / architecture / browser / runtime and converter versions:
fixture corpus revision and hashes:
acceptance group / command or manual procedure:
expected / observed / PASS | FAIL | NOT RUN:
logs / screenshots / original-before-and-after hashes:
defect IDs / reviewer / date:
owner acceptance (separate from automated result):
```

Failures and not-run cases keep their tracker rows open. Tests cannot skip required formats because a bundled dependency is missing. Screenshot changes require a human explanation against expected content, not automatic baseline replacement. A release candidate is accepted only after every mandatory group and platform passes and the owner walkthrough is recorded.
