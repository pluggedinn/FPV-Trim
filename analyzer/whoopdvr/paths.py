"""Folder layout shared by the analyzer and the web app.

    raw-dvr/<day>/<clip>.ts          footage you drop in (never modified)
    data/<day>/<clip>/source.mp4     lossless remux of the .ts (fixes timestamps)
    data/<day>/<clip>/proxy.mp4      small 480p copy for fast scrubbing in the browser
    data/<day>/<clip>/events.json    everything the analyzer found (see events.py)
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "raw-dvr"
DATA_DIR = ROOT / "data"

VIDEO_EXTS = {".ts", ".mp4", ".mov", ".avi"}


def clip_dir(day: str, clip: str) -> Path:
    return DATA_DIR / day / clip
