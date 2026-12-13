"""Gate passes and laps, using the day's track model (see track.py).

Every pass through anchor A between takeoff and the last disarm is a 'gate'
event, and the time between two passes is a lap.

If A misses a pass, another anchor shows it: two passes of anchor B between
two passes of A means one A pass is missing. We put it where it should be,
from how far B usually sits after A, and mark the laps on either side as
estimated. Laps with a crash in them are marked too. The web app only ranks
laps that are neither.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..events import ClipEvents, Event, Lap
from ..scan import SCAN_FPS
from ..track import MATCH, descriptors, find_peaks, flight_window, load_track, window_similarity

NAME = "gates"


def passes(D: np.ndarray, window: np.ndarray, lo: int, hi: int, min_gap: int) -> list[tuple[float, float]]:
    curve = window_similarity(D, window)
    curve[:lo] = -1
    curve[hi:] = -1
    return find_peaks(curve, MATCH, min_gap)


def fill_missed(a: list[float], others: list[list[float]]) -> tuple[list[float], set[float]]:
    """Insert A passes that other anchors prove were missed. Returns all A pass
    times and the set of estimated ones."""
    estimated: set[float] = set()
    for xs in others:
        # How long after an A pass this anchor usually comes.
        phases = []
        for x in xs:
            prev = [p for p in a if p < x]
            nxt = [p for p in a if p > x]
            if prev and nxt:
                phases.append(x - prev[-1])
        if len(phases) < 2:
            continue
        phase = float(np.median(phases))
        out = list(a)
        for p, q in zip(a, a[1:]):
            inside = [x for x in xs if p < x < q]
            # Every extra pass of this anchor between p and q means a missed A pass.
            for x in inside[1:]:
                t = round(x - phase, 2)
                if p < t < q:
                    out.append(t)
                    estimated.add(t)
        a = sorted(out)
    return a, estimated


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.events = [e for e in clip.events if e.detector != NAME]
    clip.laps = []
    loaded = load_track(folder.parent)
    win = flight_window(clip)
    if loaded is None or win is None:
        return
    track, windows = loaded
    lo, hi = int(win[0] * SCAN_FPS), int(win[1] * SCAN_FPS)
    min_gap = int(track.min_gap * SCAN_FPS)
    D = descriptors(feats["thumb"])

    found = [passes(D, w, lo, hi, min_gap) for w in windows]
    a_scores = dict(found[0])
    a_times, estimated = fill_missed([t for t, _ in found[0]], [[t for t, _ in f] for f in found[1:]])

    for t in a_times:
        if t in estimated:
            clip.events.append(Event("gate", t, confidence=0.4, detector=NAME,
                                     note="estimated from other anchors"))
        else:
            clip.events.append(Event("gate", round(t, 2), confidence=round(a_scores[t], 2),
                                     detector=NAME))

    crashes = [e.t for e in clip.events if e.kind == "crash"]
    for k, (s, e) in enumerate(zip(a_times, a_times[1:]), 1):
        clip.laps.append(Lap(
            index=k, start=round(s, 2), end=round(e, 2),
            crash=any(s < c < e for c in crashes),
            estimated=s in estimated or e in estimated,
        ))
