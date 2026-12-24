"""Trim in / out: from takeoff (or arm) to the final disarm, with a little padding.

With no readable OSD there is no arm or disarm, so keep everything between the
first and last sustained motion instead. Less exact: the quad being carried
counts as motion too.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..events import ClipEvents
from ..scan import SCAN_FPS
from .motion import TAKEOFF_HOLD, TAKEOFF_LEVEL, smooth

NAME = "trim"

PAD_IN = 1.0
PAD_OUT = 1.5


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.trim_in = clip.trim_out = None
    if clip.junk:
        return
    if not clip.osd_read:
        moving = smooth(feats["motion"], 0.5) > TAKEOFF_LEVEL
        hold = int(TAKEOFF_HOLD * SCAN_FPS)
        runs = [i for i in range(len(moving) - hold + 1) if moving[i : i + hold].all()]
        if runs:
            clip.trim_in = round(max(0.0, runs[0] / SCAN_FPS - PAD_IN), 2)
            clip.trim_out = round(min(clip.duration, (runs[-1] + hold) / SCAN_FPS + PAD_OUT), 2)
        return
    starts = [e.t for e in clip.events if e.kind == "race_start"] or [
        e.t for e in clip.events if e.kind == "arm"
    ]
    ends = [e.t for e in clip.events if e.kind == "disarm"]
    arms = [e.t for e in clip.events if e.kind == "arm"]
    if arms and (not ends or max(arms) > max(ends)):
        ends.append(clip.duration)  # still armed when the recording stopped
    if not starts or not ends:
        return
    clip.trim_in = round(max(0.0, min(starts) - PAD_IN), 2)
    clip.trim_out = round(min(clip.duration, max(ends) + PAD_OUT), 2)
