"""Index folders through the same services as the local reader."""

import fnmatch
from pathlib import Path

import click

from ...rendering.formats import detect
from ...runtime.context import RuntimeContext


@click.command(name="scan")
@click.argument("paths", nargs=-1, type=click.Path(exists=True))
@click.option("--recursive/--no-recursive", default=True)
@click.option("--formats", help="Comma-separated format names or file extensions")
@click.option("--incremental", "-i", is_flag=True, help="Reuse unchanged revisions")
@click.option("--exclude", "-e", multiple=True, help="Filename patterns to exclude")
@click.option("--category", help="Category for scanned documents")
@click.option("--tags", help="Comma-separated tags")
@click.option("--dry-run", is_flag=True, help="List supported files without indexing")
@click.pass_context
def scan_command(ctx, paths, recursive, formats, incremental, exclude, category, tags, dry_run):
    """Scan documents and build index for explicitly selected paths."""
    config = ctx.obj.config
    chosen = list(paths) or [
        p.get("path") if isinstance(p, dict) else p for p in config.scanner.paths
    ]
    if not chosen:
        raise click.ClickException("Select at least one document folder: docscope scan PATH")
    selected = set(formats.split(",")) if formats else None
    click.echo("Scan Configuration")
    if selected:
        click.echo("Formats: " + ", ".join(sorted(selected)))
    if incremental:
        click.echo("Mode: Incremental")
    if dry_run:
        click.echo("DRY RUN")
    runtime = None
    try:
        if not dry_run:
            runtime = RuntimeContext(config=config)
        count, failures = 0, []
        click.echo("Scanning documents…")
        for chosen_path in chosen:
            root = Path(chosen_path).expanduser().resolve()
            folder = root if root.is_dir() else root.parent
            source = runtime.documents.add_source(str(folder)) if runtime else None
            paths_iter = (
                root.rglob("*")
                if root.is_dir() and recursive
                else root.iterdir() if root.is_dir() else [root]
            )
            for path in paths_iter:
                spec = detect(path)
                if not path.is_file() or path.is_symlink() or not spec:
                    continue
                patterns = [*exclude, ".git", "node_modules", ".venv", "__pycache__", ".docscope-*"]
                if any(
                    fnmatch.fnmatch(part, pattern)
                    for part in path.relative_to(folder).parts
                    for pattern in patterns
                ):
                    continue
                if (
                    selected
                    and spec.format.value not in selected
                    and path.suffix.lstrip(".") not in selected
                ):
                    continue
                if dry_run:
                    click.echo("Would scan: " + str(path))
                    count += 1
                    continue
                try:
                    doc = runtime.documents.ingest(path, source)
                    if category is not None:
                        doc.category = category
                    if tags is not None:
                        doc.tags = [t.strip() for t in tags.split(",") if t.strip()]
                    if category is not None or tags is not None:
                        runtime.storage.store_document(doc)
                        runtime.search.indexer.index_document(doc)
                    if doc.metadata["index_state"] != "ready":
                        raise RuntimeError("Search indexing failed")
                    count += 1
                except Exception as exc:
                    failures.append(f"{path}: {exc}")
        click.echo(f"Scan complete: {count} documents; {len(failures)} failed")
        for failure in failures:
            click.echo(failure, err=True)
        if failures:
            raise click.ClickException("Some documents could not be indexed; see errors above.")
    finally:
        if runtime:
            runtime.close()
