# DocScope Product Contract

Status: completion baseline; implementation and release acceptance remain open. Updated: 2026-10-09.

## Purpose and authority

DocScope is a local reader for the user's development documentation folder. Its central workflow is **open a folder → sort and search → read implementation documents**: plans, designs, contracts, trackers, and notes, predominantly Markdown. The folder and original files remain the source of truth. Markdown editing and other document formats support this workflow; administration, imports, and statistics must not dominate it.

A user must be able to install it on a supported machine, launch normally, select their docs folder, and browse/read immediately without a development environment or a prerequisite indexing step.

The owner confirmed macOS, Windows, and Linux; documentation, PDF, Office, images, and code; Markdown as the majority format; Markdown editing and saving; and no PDF or image editing requirement. The remaining choices below are engineering baselines, not claims of delivered functionality.

This contract and the [file format contract](FILE_FORMAT_CONTRACT.md) supersede conflicting completion and feature claims in older documents. Designs describe implementation; the [acceptance plan](../acceptance/RELEASE_ACCEPTANCE.md) defines proof; the root [tracker](../../MILESTONE_STATUS.md) records current evidence. Changing a required format or dropping a platform requires an explicit scope decision recorded in the tracker.

## Required behavior

| ID | Contract | Acceptance |
|---|---|---|
| C01 | Installable application for all three operating systems, containing its Python runtime, libraries, renderer assets, fonts, and required conversion tools. No separately installed Python, Node, Docker, Office, LibreOffice, database, API key, or account. | A01 |
| C02 | Normal application launch opens a working local UI after readiness, with persistent settings and data. No terminal or manual YAML editing in the normal user journey. Port conflicts and second launches are handled automatically. | A01, A02 |
| C03 | Folder selection is explicit. Browse files/subfolders immediately, sort by filename/date/type, filter Markdown, and remember folder state. Filename search works without indexing; content indexing is an explicit action with exclusions, progress, cancellation, and retry. No automatic whole-machine scan. | A03 |
| C04 | Every valid file within the required format matrix and resource envelope has an appropriate, readable preview. Binary bytes, raw markup, missing assets, or an external-app handoff do not count as a working preview. | A04, A06–A09 |
| C05 | Markdown is the primary reading experience: complete structural rendering, working local links/assets, diagrams and math as specified, navigation, and comfortable typography. | A04 |
| C06 | Edit and explicitly save Markdown to its identified original file, with preview, recovery, permission checks, conflict detection, and atomic replacement. Never silently overwrite an external change or an unsaved draft. | A05 |
| C07 | Search indexed content and metadata; filter by type, category, and tags. Return stable document identities and matching snippets. A saved or rescanned revision becomes searchable without restarting. | A03, A10 |
| C08 | Categories/tags, export, refresh, and visible controls perform real operations. Export the selected document by ID and revision, never by a potentially duplicate title. | A10 |
| C09 | Scanned source files remain unchanged unless the user explicitly saves Markdown. Removing a source/catalog entry does not delete originals. Imports preserve original bytes. | A03, A05, A12 |
| C10 | Local-only operation by default, with authenticated local sessions, restricted filesystem access, safe document rendering, and no document execution. No telemetry or remote conversion required. | A11 |
| C11 | Opening, conversion, indexing, and saving expose truthful independent states. Errors retain the file identity and offer a useful action. One malformed file must not stop the collection. | A03, A06–A09 |
| C12 | Data, drafts, settings, and backups survive normal restart and upgrade. Failed upgrades are recoverable; uninstall preserves user data by default. | A02, A12 |
| C13 | Keyboard operation, zoom, contrast, screen-reader structure, and measurable responsiveness are part of completion. | A04, A13, A14 |
| C14 | Release claims require the exact installed artifacts, format fixtures, security checks, and owner walkthrough to pass. Existing structural checks and milestone scripts are supporting evidence only. | A01–A14 |
| C15 | Publish DocScope source under Apache License 2.0 with retained prior attribution and third-party notices. Source and binary distributions include their applicable notices. Public setup/contribution instructions remain accurate; the owner supplies the final application icon. | Distribution checks; A01, A14 |

## Platform baseline

These are initial qualification targets, not currently certified support. Pin exact OS, browser, architecture, and dependency versions in the release evidence before advertising compatibility.

| Platform | Required qualification targets | Distribution design |
|---|---|---|
| macOS | macOS 14 and a current release at candidate freeze; Apple Silicon and Intel on an OS available for each | Signed, notarized application in a DMG; separate architecture builds allowed |
| Windows | Windows 11 x64, standard user account | Signed per-user installer with Start menu shortcut and uninstall entry |
| Linux | Ubuntu 22.04 and 24.04 LTS x64, graphical desktop | Self-contained per-user bundle plus installer/desktop shortcut; no terminal dependency for routine launch |

A default browser and standard OS facilities are prerequisites. Browser qualification covers Safari on macOS, Edge on Windows, and Firefox on Linux; add Chromium coverage across platforms. Capture versions at release freeze. Linux outside the tested baseline and Windows/Linux ARM are unqualified until added with evidence. A failed platform is a release blocker, not an implicit platform removal.

Baseline qualification machine: 4 logical CPU cores, 8 GiB RAM, SSD, and 5 GiB free space plus source, index, conversion-cache, and backup storage. Publish measured installer size and working-set requirements before release; older 1 GiB disk/2 GiB RAM claims are not the new qualification envelope.

## Primary user journey

1. Install and launch DocScope, then open the development docs folder.
2. Browse its files and subfolders immediately, without waiting for indexing.
3. Sort newest/oldest or by filename/type; optionally filter to Markdown.
4. Search filenames immediately. Start indexing for content search, with visible progress/errors and partial results. Content search covers the selected root and descendants.
5. Read implementation documents in a spacious reader; use outlines, local links, tables, diagrams, and code blocks.
6. Return to the same folder/list, and retain folder, filters, and sort after restart.
7. Edit/save Markdown when needed with conflict protection; read other supported formats as supporting material.

Indexing refreshes the searchable snapshot. Direct folder browsing always reads the filesystem; the UI must distinguish those two states and offer refresh/reindex or explicit source watching.

## Scope boundaries

PDF and images are read-only: viewing, navigation, zoom, download, and print where applicable. Rotation is a temporary viewing transform, not a source edit. Office documents and code are also read-only in this release; Markdown is the only source-editing format.

Original download preserves the selected file's bytes. Export scope is explicit: JSON/YAML/CSV for document metadata, extracted content or search results as appropriate; Markdown/HTML/PDF for selected readable document content where conversion is supported. Export controls state what is included and any loss of layout; an extracted-text export must not be labeled an original copy. Markdown HTML/print output uses the same rendering policy as the reader, and fixtures must verify parity. Required preview support cannot depend on an export workaround.

OCR, audio/video playback, archive browsing, arbitrary executable previews, Office authoring, collaboration, cloud sync, AI processing, and plugin marketplace installation are deferred. Image-only PDFs must still display every page and be discoverable by filename/metadata; OCR is not needed to read them. Existing legacy enterprise/AI claims are not acceptance requirements. Network-hosted multi-user mode, Kubernetes, PostgreSQL, and Redis are separate deployment work and cannot substitute for desktop acceptance.

Unsupported, corrupt, encrypted-without-password, permission-denied, or oversized files need explicit states; they may not masquerade as successfully rendered documents. A fallback for a valid required-format fixture is a failure. See exact limits and exceptions in the [file format contract](FILE_FORMAT_CONTRACT.md).

## Completion rule

All mandatory tracker rows and A01–A14 must pass against a named candidate. Record source revision, artifact SHA-256, OS/browser, fixture corpus version, test output, screenshots, known limitations, and owner acceptance. No completion percentage is inferred from file existence, source volume, an HTTP 200, or the existence of an installer. Native installation, runtime, rendering, saved-file correctness, and owner acceptance are separate proof layers.
