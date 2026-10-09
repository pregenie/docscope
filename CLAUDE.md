# DocScope Project Guidance

## Product and completion authority

DocScope centers on opening the owner’s development docs folder, sorting/searching it, and reading implementation documents. It is being completed as a locally installable application for macOS, Windows and Linux. Markdown is the primary format and requires readable rendering plus safe source editing/saving. PDF/images are read-only; the initial release also reads Office, code and the exact formats in the contract.

Read [AGENTS.md](AGENTS.md) for repository conventions. Current scope comes from the [product contract](docs/contracts/PRODUCT_CONTRACT.md) and [format contract](docs/contracts/FILE_FORMAT_CONTRACT.md). Use the [implementation plan](IMPLEMENTATION_PLAN.md) and [completion tracker](MILESTONE_STATUS.md); do not infer completion from the archived milestone report.

## Implementation ownership

Preserve the existing Python/FastAPI architecture and plain JavaScript frontend. The current desktop runtime/source owner is `docscope/runtime/`, with adapters in `rendering/` and shared browser rendering in `web/src/renderers.js`. Other source owners are `docscope/core/`, `scanner/`, `storage/`, `search/`, `api/`, `cli/`, `plugins/`, `features/` and `web/static/`. Check actual imports before changing flat modules that share names with subpackages.

Follow the [runtime design](docs/design/INSTALLATION_AND_RUNTIME.md) and [document/reader design](docs/design/DOCUMENT_PIPELINE_AND_READER.md). New paths/APIs in those documents are proposals until implemented. Preserve concurrent edits, original files, annotations, drafts and existing records during migrations.

## Verification

Use [INSTALLATION.md](INSTALLATION.md) for current developer commands. Test with disposable profiles and synthetic files. The [acceptance plan](docs/acceptance/RELEASE_ACCEPTANCE.md) distinguishes source tests, runtime, installed artifacts, visual/file correctness and owner acceptance.

No blanket production-readiness, encryption, enterprise authentication, regulatory-compliance, throughput or format-support claims are established by the existing source. Record measured proof in the tracker. PDF/image editing, cloud/AI features and enterprise deployment are outside the initial completion scope.

The earlier guidance is [archived](docs/history/CLAUDE_2026-10-09_LEGACY.md) as historical context, not governing product specifications.
