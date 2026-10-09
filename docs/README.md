# DocScope Completion Documents

Updated: 2026-10-09. These documents define the development-docs reading workflow, implemented architecture, and remaining qualification. The tracker records current evidence; design requirements alone do not certify functionality.

## Read in this order

1. [Product contract](contracts/PRODUCT_CONTRACT.md): user requirements, platforms, scope and completion rule.
2. [File format contract](contracts/FILE_FORMAT_CONTRACT.md): exact supported formats, Markdown, readability, editing and exceptions.
3. [Installation/runtime design](design/INSTALLATION_AND_RUNTIME.md): packaging, launch, configuration, security and persistence.
4. [Document/reader design](design/DOCUMENT_PIPELINE_AND_READER.md): ingestion, data model, API, renderers and safe saves.
5. [Release acceptance](acceptance/RELEASE_ACCEPTANCE.md): corpus, platform matrix and evidence groups A01–A14.
6. [Implementation plan](../IMPLEMENTATION_PLAN.md) and [tracker](../MILESTONE_STATUS.md): order, dependencies, status and proof.

The primary owner journey is open a development documentation folder, sort/search it, and read implementation documents. Owner scope is macOS/Windows/Linux; documentation/PDF/Office/images/code; Markdown as the majority format with editing/saving; no PDF/image editing. Exact OS minima, packaging choices, resource budgets and parser/converter choices are documented engineering baselines that must be qualified. Keep requirements, implementation and observed evidence distinct.

## Maintenance

Use C01–C15 for product requirements, F01–F12 and MD01–MD06 for format behavior, DS task IDs for implementation, and A01–A14 for acceptance. Update all affected references when changing a contract. Source tests, installed behavior, visual correctness and owner acceptance stay separate in status reports.

The [historical archive](history/README.md) preserves superseded documents unchanged. Current documents take precedence over historical claims.
