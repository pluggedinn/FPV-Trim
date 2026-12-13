"""Arm / disarm from the Betaflight OSD.

Two OSD signals, both read in scan.py:

- the flight timer only counts while armed. Before the first arm it sits at
  00:00, so "armed" means "the timer is ticking", not "the timer is visible".
- the STATS screen appears on every disarm and hides the timer until the next
  arm (or until the stats are dismissed).

So: a disarm is the start of each STATS screen after the timer started
ticking, and an arm is the first tick after a STATS screen (or after the clip
starts). Video time and timer drift apart by a few percent on this DVR, so we
never compare the two clocks directly.

A clip where the timer never ticks for long is junk: no signal, someone else's
feed, or a recording where you never took off.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..events import ClipEvents, Event

NAME = "osd"

MIN_CONF = 0.85  # digit match score to trust a timer read
STATS_ON = 0.6  # STATS header match score
STATS_MIN = 0.3  # seconds: shorter blips are noise
STATS_JOIN = 0.6  # seconds: join STATS intervals separated by a flicker
MIN_TICKING = 10.0  # seconds between first and last tick, or the clip is junk
MIN_PERIOD_TICKS = 3  # fewer ticks between two STATS screens are misreads
STATS_AFTER_TICK = 2.0  # seconds: a STATS screen this soon after the last tick is the disarm


def ticks(feats: dict[str, np.ndarray]) -> np.ndarray:
    """Times where the timer's seconds went up by one between two good reads."""
    t, v, conf = feats["t"], feats["timer"], feats["timer_conf"]
    ok = (v >= 0) & (conf >= MIN_CONF)
    t, v = t[ok], v[ok]
    step = np.diff(t) < 0.15  # consecutive frames, nothing missing in between
    up = np.diff(v) == 1
    return t[1:][step & up]


def stats_intervals(feats: dict[str, np.ndarray]) -> list[tuple[float, float]]:
    t, on = feats["t"], feats["stats"] > STATS_ON
    out: list[tuple[float, float]] = []
    start = None
    for i in range(len(t)):
        if on[i] and start is None:
            start = float(t[i])
        elif not on[i] and start is not None:
            out.append((start, float(t[i])))
            start = None
    if start is not None:
        out.append((start, float(t[-1])))
    joined: list[tuple[float, float]] = []
    for a, b in out:
        if joined and a - joined[-1][1] < STATS_JOIN:
            joined[-1] = (joined[-1][0], b)
        else:
            joined.append((a, b))
    return [(a, b) for a, b in joined if b - a >= STATS_MIN]


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.events = [e for e in clip.events if e.detector != NAME]
    tk = ticks(feats)

    if len(tk) == 0 or tk[-1] - tk[0] < MIN_TICKING:
        clip.junk = True
        read_rate = float((feats["timer"] >= 0).mean()) if len(feats["timer"]) else 0.0
        clip.junk_reason = (
            "too short" if clip.duration < 15
            else "no OSD timer (no signal or someone else's feed)" if read_rate < 0.05
            else "never armed"
        )
        return
    clip.junk, clip.junk_reason = False, ""

    # Split the ticks at every STATS screen: each group is one armed period.
    stats = stats_intervals(feats)
    bounds = [s for s, _ in stats]
    periods: list[list[float]] = []
    for x in tk:
        if periods and not any(periods[-1][-1] < b < x for b in bounds):
            periods[-1].append(float(x))
        else:
            periods.append([float(x)])

    for p in (p for p in periods if len(p) >= MIN_PERIOD_TICKS):
        # The first tick comes about a second after arming.
        clip.events.append(Event("arm", round(max(0.0, p[0] - 1.0), 2), detector=NAME))
        # The timer stops on disarm, so the disarm is within a second of the last
        # tick. Use the STATS screen when it shows up then; it can be missed
        # (bright background, quad being carried), so the last tick is the backstop.
        after = [s for s in bounds if p[-1] < s < p[-1] + STATS_AFTER_TICK]
        if after:
            clip.events.append(Event("disarm", round(after[0], 2), detector=NAME, note="stats screen"))
        else:
            clip.events.append(Event("disarm", round(p[-1] + 1.0, 2), confidence=0.6,
                                     detector=NAME, note="timer stopped"))
