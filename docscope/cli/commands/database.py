"""Profile maintenance with verified backups and non-merging restores."""

import sqlite3
from pathlib import Path

import click

from ...runtime.context import RuntimeContext
from ...runtime.management import backup, restore


@click.group(name="db")
def db_group():
    """Database management commands."""


@db_group.command(name="init")
@click.pass_context
def init_command(ctx):
    """Initialize missing profile tables without deleting existing data."""
    runtime = RuntimeContext(config=ctx.obj.config)
    try:
        click.echo("Database initialized successfully: " + str(runtime.profile))
    finally:
        runtime.close()


@db_group.command(name="status")
@click.pass_context
def status_command(ctx):
    """Report actual database integrity and catalog size."""
    runtime = RuntimeContext(config=ctx.obj.config)
    try:
        database = Path(runtime.config.storage.sqlite["path"])
        with sqlite3.connect(database) as connection:
            integrity = connection.execute("PRAGMA quick_check").fetchone()[0]
        click.echo(
            f"Database Status\nBackend: sqlite\nLocation: {database}\nDocuments: {runtime.storage.count_documents()}\nIntegrity: {integrity}"
        )
        if integrity != "ok":
            raise click.ClickException("Database integrity check failed")
    finally:
        runtime.close()


@db_group.command(name="backup")
@click.pass_context
def backup_command(ctx):
    """Snapshot the catalog, imported originals, recovery versions and drafts."""
    runtime = RuntimeContext(config=ctx.obj.config)
    try:
        click.echo(backup(runtime)["path"])
    finally:
        runtime.close()


@db_group.command(name="restore")
@click.argument("backup_file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--destination",
    required=True,
    type=click.Path(path_type=Path),
    help="A new, empty profile folder",
)
def restore_command(backup_file, destination):
    """Restore verified backup bytes into a separate profile."""
    restore(backup_file, destination.expanduser().resolve())
    click.echo("Restored profile: " + str(destination))
    click.echo("Launch with DOCSCOPE_PROFILE set to this folder.")


@db_group.command(name="optimize")
@click.option("--reindex", is_flag=True, help="Rebuild derived search content from the catalog")
@click.pass_context
def optimize_command(ctx, reindex):
    """Optimize the search index, optionally rebuilding it from the catalog."""
    runtime = RuntimeContext(config=ctx.obj.config)
    try:
        if reindex:
            backup(runtime)
            runtime.search.clear_index()
            offset = 0
            while documents := runtime.storage.list_documents(limit=100, offset=offset):
                runtime.search.index_documents(documents)
                offset += len(documents)
        runtime.search.optimize_index()
        click.echo(
            "Search index verified: "
            + str(runtime.search.get_stats()["total_documents"])
            + " documents"
        )
    finally:
        runtime.close()
