"""Folder layout shared by the analyzer and the web app.

    raw-dvr/<day>/<clip>.ts|mp4|mov  footage you drop in (never modified, read directly)
    data/<day>/<clip>/proxy.mp4      small 480p copy for fast scrubbing in the browser
    data/<day>/<clip>/scan.npz       per-frame features from one decode pass (see scan.py)
    data/<day>/<clip>/motion.json    motion curve for the web timeline
    data/<day>/<clip>/events.json    everything the analyzer found (see events.py)
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "raw-dvr"
DATA_DIR = ROOT / "data"

VIDEO_EXTS = (".ts", ".mp4", ".mov")  # first one wins if a clip is there twice


def clip_dir(day: str, clip: str) -> Path:
    return DATA_DIR / day / clip
