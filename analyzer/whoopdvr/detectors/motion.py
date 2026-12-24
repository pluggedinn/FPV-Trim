"""Motion curve and takeoff.

Writes motion.json (one value per 0.2 s) for the web timeline, and adds a
'race_start' event at takeoff: the first sustained motion while armed.
Sitting on the pad, even armed, the picture barely changes. Only armed time
counts, because people pick up and fiddle with the quad while it's disarmed.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..events import ClipEvents, Event
from ..scan import SCAN_FPS

NAME = "motion"

CURVE_FRAMES = 2  # scan frames per point in motion.json (0.2 s at 10 fps)
TAKEOFF_LEVEL = 6.0  # mean abs frame difference; sitting still is ~2
TAKEOFF_HOLD = 2.0  # seconds the motion has to stay above the level (OSD changes cause ~1 s blips)
MIN_FLIGHT = 5.0  # seconds still armed after takeoff; less is a hand grabbing the quad


def smooth(x: np.ndarray, seconds: float) -> np.ndarray:
    n = max(1, int(seconds * SCAN_FPS))
    return np.convolve(x, np.ones(n) / n, mode="same")


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.events = [e for e in clip.events if e.detector != NAME]
    t, m = feats["t"], feats["motion"]

    n = CURVE_FRAMES
    curve = [round(float(x), 1) for x in m[: len(m) // n * n].reshape(-1, n).mean(1)]
    if folder:  # None while a clip is still being read
        (folder / "motion.json").write_text(json.dumps({"step": n / SCAN_FPS, "values": curve}))

    if clip.junk:
        return
    arms = sorted(e.t for e in clip.events if e.kind == "arm")
    disarms = sorted(e.t for e in clip.events if e.kind == "disarm")
    sm = smooth(m, 0.5)
    hold = int(TAKEOFF_HOLD * SCAN_FPS)
    above = sm > TAKEOFF_LEVEL
    for a in arms:
        d = next((x for x in disarms if x > a), clip.duration)
        for i in np.where((t >= a) & (t < d - MIN_FLIGHT))[0]:
            if above[i : i + hold].all():
                clip.events.append(Event("race_start", round(float(t[i]), 2), confidence=0.7,
                                         detector=NAME, note="takeoff"))
                return
