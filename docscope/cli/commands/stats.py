"""Current catalog and search statistics."""

import json

import click

from ...runtime.context import RuntimeContext


@click.command(name="stats")
@click.option("--format", "-f", type=click.Choice(["table", "json"]), default="table")
@click.pass_context
def stats_command(ctx, format):
    """Show DocScope statistics from the selected profile."""
    runtime = RuntimeContext(config=ctx.obj.config)
    try:
        result = {
            "documents": runtime.storage.count_documents(),
            "sources": len(runtime.state.list("sources")),
            "search": runtime.search.get_stats(),
            "jobs": len(runtime.state.list("jobs")),
        }
        if format == "json":
            click.echo(json.dumps(result, indent=2, default=str))
        else:
            click.echo(
                f'DocScope Statistics\nDocuments: {result["documents"]}\nSource folders: {result["sources"]}\nIndexed documents: {result["search"]["total_documents"]}'
            )
    finally:
        runtime.close()
