# Document Pipeline, Reader, and Markdown Editing Detailed Design

Status: core implementation present; remaining requirements and qualification are open. Updated: 2026-10-09. Contracts: C03–C13 and F01–F12. See the [tracker](../../MILESTONE_STATUS.md) for tested behavior and outstanding gaps.

## Product center and implemented entry path

The user opens a development documentation folder to sort, search, and read implementation documents, predominantly Markdown. The landing page is a folder browser. Immediate filesystem browsing is independent of indexing; importing files and catalog administration are secondary actions.

- `GET /api/v1/sources/{id}/entries` lists a folder immediately. `path` selects its subfolder; `q` searches descendant filenames without indexing. Sorting (`filename`, `-filename`, `modified_at`, `-modified_at`, `format`) and format filtering happen before pagination. Folders remain first. Source filesystem timestamps are preserved through indexing/tagging.
- `POST /api/v1/sources/{id}/open` ingests only the chosen file and opens its stable document ID. Unsupported items remain visible with an explicit preview-unavailable state and unchanged-original download.
- `POST /api/v1/scans` explicitly builds/refreshes the content index. Search filters by `source_id`, covers the selected root and its descendants, and returns matching snippets. Optional watching refreshes externally changed files.
- `GET/PUT /api/v1/preferences/browser` stores folder/subfolder, query mode, sort, and format in the profile. Returning from the reader retains list state; preferences survive a different launch port.
- `web/static/js/app.js` owns the canonical folder/reader/editor UI. `web/src/renderers.js` shares Markdown parsing, sanitizing, local diagrams/math/fonts, code highlighting, and PDF rendering. `npm run build` emits offline assets under `web/static/vendor/`.

The old `utils.js`/`components.js` renderer is not loaded by the current page. Binary uploads now retain original bytes. Markdown edits use actual source revisions, drafts, and atomic saves. This supersedes the documentation-only baseline's placeholder findings; it does not certify all required recovery/fidelity cases.

## Architecture and ownership

```mermaid
flowchart LR
    A[Authorized source or imported bytes] --> B[Detect and validate]
    B --> C[Catalog and source revision]
    C --> D[Text extraction and search index]
    C --> E[Preview conversion and cache]
    D --> F[Search and reader]
    E --> F
    F --> G[Markdown draft and preview]
    G --> H[Revision checked source save]
    H --> C
```

Implemented ownership: `runtime/documents.py` coordinates grants, ingestion, jobs, source bytes, and saves; `rendering/` owns format capabilities, extraction, SVG sanitization, spreadsheet presentation, and local Office conversion. `runtime/worker.py` bounds expensive parsing. Existing `storage/` and `search/` remain the single catalog and derived index. `runtime/management.py` owns active source watching and profile backup/restore; the legacy optional watcher module is not the desktop owner.

Durable sources/jobs/drafts/preferences/journals currently use namespaced JSON in `storage/state.py` alongside the catalog. The entity requirements below define invariants, not a claim that separate normalized tables or legacy-schema migrations have shipped. Remaining examples described as proposed are target interfaces and must be reconciled with the implemented routes before use.

## Data model and migration

| Entity | Required fields and invariants |
|---|---|
| SourceRoot | Opaque ID, canonical root, OS identity, explicit grant, exclusions, watch state; no implicit grant from opening a link |
| Document | Existing stable ID; root ID + relative path or managed-import ID; detected MIME/format; original name; size; source identity; SHA-256 revision; encoding/BOM/newline for text; user tags/categories kept separate from extracted metadata |
| Extraction | Document ID + source revision + extractor version; search text, text availability, warnings and page/sheet/slide anchors |
| Rendition | Document ID + source revision + renderer/config/font version; state, bounded resource manifest, navigation metadata, warnings and errors |
| Job | ID, type, document/root revision, durable state, attempt, counts, cursor, error, cancellation request, event sequence and timestamps |
| Draft | Document ID + editor-session ID; base revision; content; encoding choice; saved-at timestamp; recovery/acknowledgement state |
| SaveJournal | Save ID, expected revision, before-image location, staged file, desired hash, state and resulting revision; survives process failure |

Create schema migrations preserving existing IDs, paths, originals and annotations. Back up first; populate missing revisions lazily by reading source bytes. Do not infer source authority from an old `path` string; legacy entries become linked only after root validation. Preserve uploads whose original bytes were not retained as legacy text records with a visible limitation; do not reconstruct fictitious PDFs from extracted strings.

Identity is not the content hash: two different files with identical bytes remain distinct documents. Overlapping source roots must not duplicate a single canonical file; record memberships. Use OS file identity to reconcile unambiguous moves; ambiguous moves become reviewable missing/new records without losing annotations. Case normalization follows the actual filesystem, not unconditional lowercasing. Normal rescans keep the document ID and user annotations.

## Ingestion, jobs and consistency

1. Validate a source grant or stream an import to a restricted managed location. Keep original bytes; enforce size limits while streaming.
2. Inspect extension/signature/encoding without executing content. UTF-8 is the first text candidate; honor BOMs and validate other detected encodings. Never use `errors='ignore'`. Uncertain decoding exposes a selectable encoding and disables save until round-trip safety is established.
3. Capture file identity/stat and strong hash; recheck after extraction. If the file changed, mark the attempt superseded and retry the new revision with bounded backoff.
4. Commit catalog and durable extraction/preview/index jobs. Return a job ID immediately for long operations. Search text is independent of the rendering payload and original bytes.
5. Extract text and build the first useful preview in isolated workers. Update separate `extraction_state`, `preview_state`, and `index_state`; commit before emitting events.
6. A serialized search writer applies committed revisions idempotently. Reconcile on startup; a stale task cannot overwrite a newer revision. Rebuild into a new index and swap only after validation.
7. Watcher events use the same pipeline, debounce duplicates, and detect app-originated saves. On restart/reconnect run a source reconciliation; watchers alone are not a guarantee against missed changes.

Scan counts distinguish discovered, processed, readable, indexed, skipped, warned and failed. Discovery may not know the final total; show an indeterminate phase rather than a false percentage. Cancellation preserves completed records; resumed jobs use a checkpoint. Polling returns authoritative state if WebSocket delivery fails; sequence numbers allow clients to detect gaps and refetch. Exceptions must not be reported as successful scans.

Removing a root stops jobs/watchers and removes or marks its catalog membership after an explicit user action; source files remain untouched. A deleted or unavailable source has a `missing` state. Previously cached content, if retained, is labeled as a dated cached revision and cannot be edited as though the source still exists.

## Proposed local API contract

All endpoints require the local session/grant policy in the [runtime design](INSTALLATION_AND_RUNTIME.md). Extend `/api/v1` with additive response fields where possible; audit and adapt existing frontend/CLI callers before changing meanings. Contract-test old callers or explicitly version breaking changes.

| Operation | Proposed interface and behavior |
|---|---|
| Capabilities | `GET /api/v1/capabilities`: renderer versions, qualified formats, edit capability, limits and availability; UI uses this registry |
| Register source | `POST /api/v1/sources`: consumes one-time picker grant; returns root ID; raw arbitrary paths are insufficient |
| Scan | `POST /api/v1/scans` with root IDs/options; `202 {job_id}`; `GET /jobs/{id}` and `POST /jobs/{id}/cancel` |
| Document | `GET /documents/{id}`: metadata, revisions, independent states, warnings and allowed actions; no giant binary-as-JSON content |
| Preview | `GET /documents/{id}/preview?revision=...`: `200` manifest if ready; `202` job/state if building; `409` for obsolete revision |
| Original | `GET /documents/{id}/original?revision=...`: authorized streamed bytes, safe MIME/disposition, range requests for PDFs; never arbitrary paths |
| Asset | `GET /documents/{id}/assets/{asset_id}`: resolve from revision-bound manifest; session checked; no path escape or remote proxy |
| Markdown source | `GET /documents/{id}/source`: raw decoded source plus encoding/newline metadata and strong ETag; F01 only for editing |
| Draft | `PUT /documents/{id}/drafts/{editor_id}`: persist draft/base revision; explicit acknowledge/discard operations; never source writes |
| Save | `PUT /documents/{id}/source`, `If-Match` strong ETag, save ID and text; returns source revision and independent index state |
| Save As | `POST /documents/{id}/save-as`: chosen destination grant and expected destination state; creates a new identity; refuses unapproved overwrite |
| Export | `POST /documents/{id}/exports`: exact source revision and output format; returned artifact/job is independent of title |

Preview manifests include `document_id`, `source_revision`, `renderer`, `renderer_version`, `state`, `resources`, `outline`, `page_count`/`sheet_names`, `warnings`, and `error`. Resource IDs are opaque, revision-bound and cannot be reused across documents. Browser-authenticated image/PDF requests use the same session; sandboxed contexts receive only bounded prevalidated resource blobs, not a general credential.

Errors use `{code, message, document_id?, job_id?, retryable, details}` without raw secrets/stack traces. Preserve HTTP semantics: 401 unauthenticated, 403 grant/permission denied, 404 missing identity/source, 409 revision/destination conflict, 413 resource limit, 415 unsupported editing format, 422 invalid input, 428 missing save precondition, and 507 insufficient storage. Worker timeouts become persisted failures with Retry. Do not catch and rewrite known errors into a generic 500.

## Reader and renderer design

Use a dedicated route such as `/documents/{id}` with back navigation. Preserve search/filter state and per-document scroll/page/sheet position. Reader chrome supplies title/path, format/revision, outline, find, width/font/zoom, theme, original download and allowed actions. Display pending/warning/failure states in the reading surface with useful recovery, not a toast alone.

One format registry drives scanner eligibility, detected MIME, extraction, renderer selection, capability reporting and Edit availability. Do not maintain conflicting frontend dropdown lists. All renderer assets must be packaged; runtime network fetching is not permitted for core rendering.

### Markdown

Replace regex rendering with a pinned `markdown-it` pipeline plus explicit extensions for tables/tasks/footnotes/anchors/front matter. Parse to tokens before link rewriting, highlighting and outline generation. Support safe embedded HTML through a strict allowlist and final DOMPurify sanitization after all markup-producing transforms; escaping raw source alone is insufficient. Prefix generated IDs, reject unsafe protocols/event handlers, and test plugin output. [markdown-it safety guidance](https://github.com/markdown-it/markdown-it/blob/master/docs/safety.md), [DOMPurify](https://github.com/cure53/DOMPurify).

Use locally packaged Mermaid in strict mode for diagram blocks and KaTeX with trust disabled, bounded expansion and accessible output for math. Ignore document directives that attempt to weaken policy. Give each render an isolated configuration; include generated SVG/MathML in the final sanitization policy without allowing executable content. [Mermaid security levels](https://mermaid.js.org/config/schema-docs/config-properties-securitylevel.html), [KaTeX options](https://katex.org/docs/options.html).

Resolve relative assets/links server-side from the source document's directory within approved roots, preserving fragment and percent-encoding semantics. Cross-root links require an existing grant. External `http(s)` links open only on user activation; external images/styles are blocked by default. No `file:`, `javascript:`, credential-bearing URL, or arbitrary loopback fetch. Source previews, editor previews and Markdown exports share the same policy/version.

Parse/render larger documents off the UI thread where supported, bound expansion, and progressively mount blocks without breaking anchors/find/copy. Cache by source revision, renderer version and options; rendering an older revision must not replace a newer editor preview. UI events cannot execute content from a document.

### PDF, Office and images

- PDF: bundle PDF.js display/viewer code, matching worker, CMaps/fonts and locale assets. Use authorized original bytes and lazy page rendering; retain text layer, page navigation, thumbnails, find and print. Disable document scripts, launch actions and edit/annotation tools. Image-only PDFs show pages with a separate search limitation. [PDF.js architecture and assets](https://mozilla.github.io/pdf.js/getting_started/).
- Office documents/slides: bounded local conversion creates a PDF/page manifest plus text/notes extraction. Validate page counts and reference content. Bundle fonts with fallback metrics and warnings. No reliance on installed Microsoft Office or a remote viewer. Conversion is read-only and must not alter originals.
- Spreadsheets: a virtualized grid reads original stored cells/formulas, formatting, sheet order and merges. Cached formula results remain distinct from formulas and unavailable results. A separate chart/page rendition supplies visual objects. Validate that the selected converter cannot silently replace cached values through recalculation; if it cannot, select another adapter. Never run macros/external links or use print pagination as the only sheet-reading surface.
- Images: use native browser decoding for proven formats and bundled decoders for TIFF/BMP/color normalization as needed. Preserve the original; derived previews correct orientation and respect profiles/transparency. SVG is sanitized/rasterized in isolation. GIF/WebP animation has pause controls; TIFF supports page selection.

### Other document formats

HTML is sanitized into an isolated, non-scriptable frame. Validate local CSS resources and remove imports/network URLs, forms, scripts, embedded browsing contexts and application-affecting styles. CSS isolation must not destroy required readable structure. Code/text is escaped before highlighting, with wrap/copy/line controls. Structured files offer formatted and exact-source views. CSV/TSV uses a real quoted-field parser and virtualized cells; spreadsheet-like strings are never evaluated. Notebook previews show stored cells/outputs only; discard active widgets/JavaScript while retaining safe text/table/image output.

## Markdown editing transaction

Use one editor component with source, live preview and keyboard save; changing view does not reset undo or selection. Debounce draft persistence, show its state and keep a local emergency buffer if the service is unavailable. Drafts are scoped per document/editor session; two tabs must not silently overwrite one another's draft. Editing a preview never serializes HTML back to Markdown.

1. Read the original bytes, verify text round-trip, obtain a strong SHA-256 ETag and capture path/file identity. Display the actual source destination. Draft uses this base revision.
2. On Save, acquire a per-document application lock, check session/write grant and current canonical path, reopen/revalidate source identity and hash, and reject a mismatched `If-Match`. Use available OS locking to coordinate; do not assume third-party editors honor it.
3. Persist a save journal and before-image; encode the draft preserving BOM/newlines. Stage a temporary file beside the original, preserve permissions, flush and sync it. Failed preparation leaves the original intact.
4. Recheck identity/revision immediately before replacement; abort on detectable conflict. Atomically replace through the qualified OS adapter and sync the directory where supported. Verify resulting bytes/hash. On Windows, handle open-file sharing violations explicitly rather than falling back to truncation.
5. Record filesystem success in the journal, update catalog metadata, invalidate older previews, and enqueue durable extraction/index work. Filesystem and database are not one transaction: on post-write DB failure, report source saved with repair pending and replay the journal on restart. Never tell the user to repeat a destructive save blindly.
6. Acknowledge the saved revision to the editor, clear only the matching acknowledged draft, preserve recovery data, and show indexing separately. Watcher events deduplicate against the saved revision.

An uncooperative external writer can race filesystem replacement; preserve the preimage and draft and detect divergences through revision/identity rechecks and post-save reconciliation. Do not claim generic filesystem compare-and-swap guarantees. Where the adapter cannot safely replace a file, fail with Save As rather than perform an unsafe in-place write.

Conflicts keep draft and current source available side by side. Reload/Discard is explicit; Save As uses a newly chosen destination with its own permission and overwrite checks. Recovery after restart replays incomplete journals conservatively and offers draft restoration; it never automatically writes an abandoned draft to a source file. Recovery entries remain until acknowledged or an explicit retention policy permits removal; quota exhaustion must stop safely and explain how to free space.

## Verification and delivery

DS-030 establishes preserved bytes, revisions and jobs. DS-040/DS-050 build Markdown rendering/reader first; DS-060 adds source editing after DS-020/DS-120 boundary controls. DS-070–DS-100 implement the remaining required renderers. DS-110 reconciles search, annotations and export. DS-150 adds fixtures and end-to-end checks; DS-160 qualifies performance. See [A03–A11](../acceptance/RELEASE_ACCEPTANCE.md) for negative cases, visual proof and exact assertions.
