"""Keep test discovery and API initialization away from the user's real profile."""

import os
import tempfile
from pathlib import Path

_profile = tempfile.TemporaryDirectory(prefix="docscope-tests-")
os.environ["DOCSCOPE_PROFILE"] = _profile.name
os.environ["DOCSCOPE_INDEX_DIR"] = str(Path(_profile.name) / "search_index")
