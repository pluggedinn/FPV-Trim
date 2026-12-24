"""Crashes.

Done: a disarm after takeoff that is followed by another arm (crash, disarm,
turtle or re-arm, keep going). Arming and disarming on the pad before takeoff
doesn't count.

TODO: crashes without a disarm (bounce off a gate and keep flying), from a
motion spike followed by a drop.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..events import ClipEvents, Event

NAME = "crash"

REARM_WINDOW = 60.0  # seconds: re-arming later than this is a new flight, not a crash
SAME_CRASH = 8.0  # seconds: turtle mode takes a second disarm and re-arm to get out of


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.events = [e for e in clip.events if e.detector != NAME]
    if clip.junk:
        return
    starts = [e.t for e in clip.events if e.kind == "race_start"]
    if not starts:
        return
    takeoff = starts[0]
    arms = sorted(e.t for e in clip.events if e.kind == "arm")
    last = -1e9
    for d in sorted(e.t for e in clip.events if e.kind == "disarm"):
        if d <= takeoff or d - last < SAME_CRASH:
            continue
        rearm = next((a for a in arms if a > d), None)
        if rearm is not None and rearm - d < REARM_WINDOW:
            last = d
            clip.events.append(Event("crash", d, confidence=0.8, detector=NAME,
                                     note=f"disarm, re-armed after {rearm - d:.1f}s"))
