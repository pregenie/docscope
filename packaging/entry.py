"""Frozen entry point for desktop launch, CLI, and isolated parser children."""

import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    if len(sys.argv) > 1 and sys.argv[1] == "--parse-worker":
        from docscope.runtime.worker import main

        main(sys.argv[2])
    else:
        if len(sys.argv) == 1:
            sys.argv.append("start")
        from docscope.cli.cli import main

        main()
