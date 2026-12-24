"""The list of footage folders that have been opened, newest last."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .paths import LIBRARY


def register(folder: Path) -> None:
    try:
        entries = json.loads(LIBRARY.read_text())
    except (OSError, ValueError):
        entries = []
    entries = [e for e in entries if e["path"] != str(folder)]
    entries.append({"path": str(folder), "opened": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    tmp = LIBRARY.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(entries, indent=2))
    tmp.replace(LIBRARY)
