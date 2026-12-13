"""Trim in / out: from takeoff (or arm) to the final disarm, with a little padding."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..events import ClipEvents

NAME = "trim"

PAD_IN = 1.0
PAD_OUT = 1.5


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.trim_in = clip.trim_out = None
    if clip.junk:
        return
    starts = [e.t for e in clip.events if e.kind == "race_start"] or [
        e.t for e in clip.events if e.kind == "arm"
    ]
    ends = [e.t for e in clip.events if e.kind == "disarm"]
    if not starts or not ends:
        return
    clip.trim_in = round(max(0.0, min(starts) - PAD_IN), 2)
    clip.trim_out = round(min(clip.duration, max(ends) + PAD_OUT), 2)
