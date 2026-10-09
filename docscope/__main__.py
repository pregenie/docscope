#!/usr/bin/env python3
"""
DocScope main entry point - allows running with python -m docscope
This automatically starts the UI for easy setup.
"""

import sys

from .cli.cli import cli

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--parse-worker":
        from .runtime.worker import main

        main(sys.argv[2])
        raise SystemExit(0)
    # If no arguments provided, default to 'start' command
    if len(sys.argv) == 1:
        sys.argv.append("start")

    cli()
