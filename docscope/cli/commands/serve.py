"""Run the same authenticated local application used by the desktop launcher."""

import click


@click.command(name="serve")
@click.option("--host", default="127.0.0.1", type=click.Choice(["127.0.0.1", "localhost"]))
@click.option("--port", "-p", default=8080, type=int)
@click.option(
    "--reload", is_flag=True, help="Accepted for compatibility; restart to reload safely."
)
@click.option("--open-browser/--no-browser", default=False)
@click.option(
    "--log-level", default="warning", type=click.Choice(["debug", "info", "warning", "error"])
)
@click.pass_context
def serve_command(ctx, host, port, reload, open_browser, log_level):
    """Serve the local UI. The printed connection URL establishes your session."""
    from ...runtime.launcher import launch

    if reload:
        click.echo("Live reload is disabled to preserve active edits. Restart after code changes.")
    launch(ctx.obj.config.profile, port, open_browser, log_level, config=ctx.obj.config)
