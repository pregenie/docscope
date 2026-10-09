# File Format, Reading, and Markdown Editing Contract

Status: required completion behavior; not a current support certification. Updated: 2026-10-09.

This document implements C04–C06, C09, C11, and C13 of the [product contract](PRODUCT_CONTRACT.md). Required rows apply on every qualified platform. An extension in an enum, a dependency, or extracted text does not prove preview support.

## Required format matrix

| ID | Files | Required reading behavior | Search and editing |
|---|---|---|---|
| F01 | `.md`, `.markdown`, `.mkd` (case-insensitive) | Structured Markdown reader described below | Full text; edit and save |
| F02 | `.txt`, `.text`, `.log` | Encoding-aware text, preserved whitespace, optional wrapping and line numbers | Full text; read-only |
| F03 | `.html`, `.htm`, `.xhtml` | Sanitized document layout, headings, lists, tables, local images and styles; isolated from application UI | Extracted text; read-only; scripts/forms inactive |
| F04 | `.json`, `.jsonl`, `.yaml`, `.yml`, `.xml` | Readable structure/syntax; JSONL by record; expandable or formatted view plus exact source view; parse errors have location | Text; read-only |
| F05 | `.csv`, `.tsv` | Tabular grid with headers, quoted/multiline fields, row/column navigation and exact cell values | Cell text; read-only |
| F06 | `.py`, `.pyw`, `.pyi`, `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.go`, `.rs`, `.java`, `.c`, `.h`, `.cpp`, `.hpp`, `.cs`, `.css`, `.scss`, `.sh`, `.bash`, `.zsh`, `.ps1`, `.sql`, `.toml`, `.ini`, `.cfg`, `Dockerfile`, `Makefile` | Escaped, syntax-highlighted source; selectable text, line numbers, copy and wrap controls; unknown language stays readable | Full text; read-only; never execute |
| F07 | `.ipynb` | Ordered Markdown/code cells and stored text/table/image outputs; label unexecuted cells; no kernel or widget execution | Stored textual content; read-only |
| F08 | `.pdf` | Original page layout, page count/navigation, thumbnails, fit/zoom, text selection/search when a text layer exists, print/download | Extracted text where available; read-only |
| F09 | `.docx`, `.doc`, `.odt`, `.rtf` | Paginated local conversion preserving readable headings, lists, tables, embedded images, footnotes and page order | Extracted text; read-only |
| F10 | `.xlsx`, `.xls`, `.ods` | Sheet tabs, navigable grid, formatted values, merged cells and formulas as inspectable source; chart/drawing or page preview in addition to grid | Cell text; read-only; no macros, formula execution or external refresh |
| F11 | `.pptx`, `.ppt`, `.odp` | Slide thumbnails, correct slide order, readable text, diagrams, charts and embedded images; expose stored speaker notes | Slide and note text; read-only; no animations required |
| F12 | `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.svg` | Fit/actual size/zoom/pan; correct orientation, aspect ratio, transparency and color handling; TIFF page navigation; animation play/pause for GIF/WebP; sanitized SVG | Filename/metadata; read-only; OCR deferred |

The default scan enables these formats. Case, spaces, non-ASCII names, and long paths within OS limits must work. Referenced image assets inside an authorized source root must resolve even if excluded from indexing. Detection combines extension and content checks; a mismatch produces a useful warning and selects only a safe validated handler.

`.mdx` gets a readable source preview with an explicit unsupported-JSX notice; JSX must never execute. HEIC/AVIF, archives, audio/video, unknown binary files, and documentation dialects outside this matrix are not certified formats. Present their metadata and original-download option; do not decode them as arbitrary UTF-8 or claim full support. Macro-enabled Office extensions are outside the initial matrix; embedded macros in legacy required formats remain disabled.

## Markdown requirements

| ID | Requirement | Required fixtures |
|---|---|---|
| MD01 | CommonMark structure: H1–H6, paragraphs, hard/soft breaks, nested ordered/unordered lists, emphasis, escapes, blockquotes, rules, links and images | Each element plus combinations and Unicode |
| MD02 | GFM-style tables, task lists, strikethrough, autolinks and fenced code; preserve code bytes on copy | Wide/multiline table cells, nested tasks, backticks, known/unknown languages |
| MD03 | Stable prefixed heading anchors and outline; resolve relative links, percent-encoded paths, fragments and local assets against the containing file | Duplicate/non-ASCII headings; nested folders; spaces; missing and out-of-root targets |
| MD04 | YAML front matter displayed as optional metadata, not lost or interpreted as body headings; preserve exactly when editing | Title/tags, delimiters, malformed front matter |
| MD05 | Footnotes, Mermaid diagrams, inline/display math, and safe embedded HTML such as `details`/`summary` | Footnote backlinks; flow/sequence diagrams; math; unsafe HTML |
| MD06 | Read/Source/Edit modes share one parser/render policy. Preview failure preserves source and draft and names the failing block | Parser/converter failure and malformed extension syntax |

CommonMark and GFM are the structural baselines, with the explicitly listed extensions above. Pin parser and extension versions and fixture expectations; do not invent a second regex parser. [CommonMark specification](https://spec.commonmark.org/), [GFM specification](https://github.github.com/gfm/).

Mermaid and math resources must ship locally. Disable diagram interactions, scripts, and external resource fetching. A malformed diagram or formula may show its source plus an error; a valid acceptance fixture must render. Tables scroll within their own region; code fences are highlighted as code, never parsed as prose. Relative links stay within approved roots; a missing target offers a clear recovery message without silently navigating elsewhere.

## Readability and accessibility

- Default prose: 18 px, line height at least 1.55, approximately 65–85 characters per line. User controls font size, reading width, theme and code wrapping; preferences persist.
- Use a dedicated reader route with back navigation, document title/path, outline, find, and stable scroll position. Preserve collection search/filter position when returning. A cramped modal is insufficient for long documents.
- Headings, tables, lists, code, figures and captions retain hierarchy and spacing. Wide code/tables scroll locally; controls and prose remain usable at 200% zoom and a 360 px viewport.
- Provide visible keyboard focus, sensible focus return, labeled controls, semantic landmarks/table headers, and text equivalents/labels for diagrams and images. Target text contrast of at least 4.5:1 and control/focus contrast of at least 3:1.
- Theme changes affect reader chrome and prose. Do not invert PDF pages, Office pages, photographs, or original colors by default. Missing fonts receive a legible local fallback, with layout warnings where material.
- Large documents render progressively with a visible total/count and access to the remainder. No silent truncation, blank pages, clipped cells, perpetual spinners, or success messages hiding conversion errors.

## Markdown editing and saving

Only F01 exposes Edit/Save. Keep PDF/image/Office/code viewers free of editing controls. Show the real save destination, unsaved indicator, Read/Edit/Preview controls, explicit Save, and Save As. Keyboard save must match the visible Save action.

Load raw Markdown and a strong source-byte revision. Preserve encoding, BOM, newline convention, front matter, whitespace, and final newline unless deliberately edited. Keep a recoverable local draft distinct from the source; typing/preview never writes the original. Display recovery after tab/app/crash restart. Navigation or shutdown with a dirty draft offers Save, Discard, or Cancel; Discard requires an explicit choice and does not delete unrelated recovery data.

Saving rechecks root permission, resolved file identity, and revision. On external change, preserve both versions and return a conflict with Compare, Reload after confirmation, or Save As. Never automatically retry by overwriting. Read-only permissions, disk full, changed symlink, removed file, and converter/index failures must have specific outcomes.

Write using a same-directory temporary file, flush, validate, and atomic replace with recovery evidence. Coordinate application writers and use the strongest available OS file identity/locking checks; a detectably concurrent non-cooperating external writer must trigger conflict/recovery, not a false guarantee of exclusive access. Original permissions must survive. Only report Saved after the filesystem write succeeds; report indexing separately and retry it without resaving. A no-op save must leave source bytes unchanged. See the [detailed pipeline design](../design/DOCUMENT_PIPELINE_AND_READER.md).

## Resource envelope and exceptions

Initial required minimum envelope: Markdown/text/code/structured files up to 10 MiB; PDFs up to 100 MiB and 1,000 pages; Office files up to 100 MiB, 1,000 document pages or 500 slides; spreadsheets up to 100 sheets and 1,000,000 populated cells; images up to 100 MiB and 100 megapixels, multipage TIFF up to 200 pages. Limits are checked before and during expansion, with a 1 GiB decompressed-container cap. These are engineering requirements to qualify, not measured current capacity.

Within this envelope use lazy pages, virtualized rows, and bounded workers rather than loading everything into the browser. Above limits return `too_large` with the applicable limit and safe original access; do not freeze the application. A needed reduction of the envelope must be recorded as a contract change, not hidden in code.

Distinct user-visible states: `queued`, `processing`, `ready`, `ready_with_warnings`, `unsupported`, `locked`, `missing`, `permission_denied`, `too_large`, `failed`, and `cancelled`. A scanned/image-only PDF is viewable, with a separate `text_unavailable` search warning. Protected documents without an unlocked copy show `locked`; password entry/decryption is deferred and may not leak passwords to logs. Corrupt files show `failed` and retain the original. Metadata-only fallback is not `ready` for a required, valid file.

Office layout need not be pixel-identical to Microsoft Office. All text, page/slide order, tables, cell values, images and charts must remain readable and materially complete on the reference corpus. Show font substitution or unsupported-object warnings. Spreadsheet conversion must not silently recalculate cached values or fetch links; when no cached result exists, show the formula and an unavailable-result warning. Missing chart/page conversion cannot be hidden behind an otherwise working grid.
