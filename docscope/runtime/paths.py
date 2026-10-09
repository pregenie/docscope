"""Resolve persistent application paths independently of the working directory."""

import os
from pathlib import Path

from platformdirs import user_data_path


def profile_path(profile: str | Path | None = None) -> Path:
    """Return the selected profile without creating it or reading legacy data."""
    selected = profile or os.environ.get("DOCSCOPE_PROFILE")
    return (
        Path(selected).expanduser().resolve()
        if selected
        else user_data_path("DocScope", appauthor=False)
    )


def prepare_profile(profile: Path) -> None:
    """Create private mutable directories outside the installed application."""
    profile.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("cache", "imports", "drafts", "recovery", "jobs", "logs", "backups"):
        (profile / name).mkdir(exist_ok=True, mode=0o700)
