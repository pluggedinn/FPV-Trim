"""Arm / disarm from the text on screen (scan.py / ocr.py), whatever the font or layout.

Two independent signals, so either still works if an OSD lacks the other:

- words: "ARMED" flashes up on arming; "DISARMED" or the post-flight stats
  screen shows on disarming.
- the flight timer: some "MM:SS" on screen that counts up one second per
  second. It is found by that behaviour, not by where it sits. It only counts
  while armed, so it starting is an arm and it stopping is a disarm.

A word wins over the timer when both see the same moment, because it is
sharper. A clip that is never armed for long is junk. A clip with no readable
OSD at all is not: trim.py falls back to motion for it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from ..events import ClipEvents, Event
from ..ocr import TIME

NAME = "osd"

# Spaces are already stripped and letters upper-cased by ocr.py.
ARM_WORD = re.compile(r"^\W*ARMED\W*$")
DISARM_WORD = re.compile(r"DISARM|STATS|TOTALARM|TOTALFLIGHT")

SAME_SPOT = 0.04  # of the frame: reads this close belong to the same OSD element
TICK_WINDOW = 3.0  # seconds either side to check that a timer read fits the count
TICK_TOLERANCE = 1.2  # seconds a read may be off from counting 1 s per second
TICK_SUPPORT = 3  # other reads that must agree
RUN_GAP = 3.0  # seconds without a fitting read that ends a ticking run
MIN_RUN = 3.0  # seconds: shorter ticking is noise
SAME_MOMENT = 3.0  # seconds: a word and the timer this close are one event
WORD_GAP = 0.9  # seconds: the same word again within this is the same showing
MIN_ARMED = 10.0  # total armed seconds below this is junk
MIN_EARLIER_FLIGHT = 5.0  # a disarm word this late, with no arm seen, means we started armed


def load_ocr(path: Path) -> tuple[float, list[list]]:
    d = json.loads(path.read_text())
    return d["fps"], d["frames"]


def word_times(fps: float, frames: list[list], pattern: re.Pattern) -> list[float]:
    """Start time of each separate showing of a word."""
    out: list[float] = []
    last = -1e9
    for i, items in enumerate(frames):
        if any(pattern.search(text) for text, _, _ in items):
            t = i / fps
            if t - last > WORD_GAP:
                out.append(t)
            last = t
    return out


def timer_reads(fps: float, frames: list[list]) -> list[list[tuple[float, int]]]:
    """(time, seconds) reads of every MM:SS element, grouped by screen position."""
    spots: list[tuple[float, float, list]] = []
    for i, items in enumerate(frames):
        # The stats screen lists flight times that aren't the running timer.
        if any(DISARM_WORD.search(text) for text, _, _ in items):
            continue
        for text, x, y in items:
            m = TIME.search(text)
            if not m:
                continue
            read = (i / fps, int(m[1]) * 60 + int(m[2]))
            for sx, sy, reads in spots:
                if abs(sx - x) < SAME_SPOT and abs(sy - y) < SAME_SPOT:
                    reads.append(read)
                    break
            else:
                spots.append((x, y, [read]))
    return [reads for _, _, reads in spots]


def ticking_runs(reads: list[tuple[float, int]]) -> list[tuple[float, float]]:
    """Stretches where the value counts up with the clock."""
    fitting = []
    for t, v in reads:
        near = [(t2, v2) for t2, v2 in reads if 0 < abs(t2 - t) <= TICK_WINDOW]
        agree = [v2 for t2, v2 in near if abs((v2 - v) - (t2 - t)) <= TICK_TOLERANCE]
        # A frozen timer also "agrees" over a second, so the value has to move.
        if len(agree) >= TICK_SUPPORT and any(v2 != v for v2 in agree):
            fitting.append((t, v))
    # While it counts, time minus value stays put; a stop pushes it up. Compare
    # against the recent median so one misread digit doesn't split a run.
    runs: list[list[tuple[float, int]]] = []
    for t, v in fitting:
        if runs:
            t0, _ = runs[-1][-1]
            if t - t0 <= RUN_GAP and abs((t - v) - _offset(runs[-1][-6:])) <= TICK_TOLERANCE:
                runs[-1].append((t, v))
                continue
        runs.append([(t, v)])
    # Stray misreads make tiny runs. And if the timer comes back after a gap
    # having counted all of it, it never stopped.
    joined: list[list[tuple[float, int]]] = []
    for run in (r for r in runs if len(r) >= TICK_SUPPORT):
        if joined and abs(_offset(run[:6]) - _offset(joined[-1][-6:])) <= TICK_TOLERANCE:
            joined[-1] += run
        else:
            joined.append(run)
    out = []
    for run in joined:
        # The first change comes about a second after counting began.
        changes = [t for (_, a), (t, b) in zip(run, run[1:]) if b != a]
        if changes and changes[-1] - changes[0] >= MIN_RUN - 1:
            out.append((max(0.0, changes[0] - 1.0), changes[-1] + 1.0))
    return out


def _offset(reads: list[tuple[float, int]]) -> float:
    return float(np.median([t - v for t, v in reads]))


def flight_timer(fps: float, frames: list[list]) -> list[tuple[float, float]]:
    """Ticking runs of the flight timer. Some OSDs also show time since power-on,
    which never stops, so among ticking elements take the one that ticks least."""
    candidates = [runs for reads in timer_reads(fps, frames) if (runs := ticking_runs(reads))]
    if not candidates:
        return []
    totals = [sum(b - a for a, b in runs) for runs in candidates]
    longest = max(totals)
    # Ignore spots that barely ticked (noise) when there's a real one.
    real = [(total, runs) for total, runs in zip(totals, candidates) if total >= 0.25 * longest]
    return min(real, key=lambda x: x[0])[1]


def armed_periods(
    arm_words: list[float], disarm_words: list[float], runs: list[tuple[float, float]], end: float
) -> list[tuple[float, float, str, str]]:
    """Merge words and timer into (arm, disarm, arm source, disarm source)."""
    signals = [(t, "arm", "word") for t in arm_words] + [(t, "disarm", "word") for t in disarm_words]
    for a, b in runs:
        for t, kind in ((a, "arm"), (b, "disarm")):
            words = arm_words if kind == "arm" else disarm_words
            if not any(abs(t - w) <= SAME_MOMENT for w in words) and t < end - 1.0:
                signals.append((t, kind, "timer"))
    # A quick disarm and re-arm can flash "ARMED" too briefly to catch, while
    # the timer just carries on. Still counting after a disarm means re-armed.
    for t in disarm_words:
        if any(a < t < b - SAME_MOMENT for a, b in runs) and not any(t < w <= t + SAME_MOMENT for w in arm_words):
            signals.append((t + 0.5, "arm", "timer"))
    signals.sort(key=lambda x: (x[0], x[1] == "arm"))

    periods = []
    armed: tuple[float, str] | None = None
    for t, kind, source in signals:
        if kind == "arm" and armed is None:
            armed = (t, source)
        elif kind == "arm" and source == "word" and t - armed[0] > SAME_MOMENT:
            # "ARMED" only shows on arming, so a disarm went by unseen just before.
            periods.append((armed[0], t - 0.5, armed[1], "rearm"))
            armed = (t, source)
        elif kind == "disarm" and armed is not None:
            periods.append((armed[0], t, armed[1], source))
            armed = None
        elif kind == "disarm" and not periods and source == "word" and t > MIN_EARLIER_FLIGHT:
            periods.append((0.0, t, "start", source))  # already armed when recording began
    if armed is not None:
        periods.append((armed[0], end, armed[1], "end"))  # still armed when it ended
    return periods


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    clip.events = [e for e in clip.events if e.detector != NAME]
    fps, frames = load_ocr(folder / "ocr.json")
    arm_words = word_times(fps, frames, ARM_WORD)
    disarm_words = word_times(fps, frames, DISARM_WORD)
    reads = timer_reads(fps, frames)
    runs = flight_timer(fps, frames)
    # A timer that is on screen but never ticks still means the OSD was read.
    clip.osd_read = bool(arm_words or disarm_words or any(len(r) >= 5 for r in reads))

    periods = armed_periods(arm_words, disarm_words, runs, clip.duration)
    armed_total = sum(b - a for a, b, _, _ in periods)

    clip.junk, clip.junk_reason = False, ""
    if clip.duration < 15:
        clip.junk, clip.junk_reason = True, "too short"
    elif clip.osd_read and armed_total < MIN_ARMED:
        clip.junk, clip.junk_reason = True, "never armed"
    if clip.junk:
        return

    notes = {"word": "on-screen text", "timer": "flight timer", "start": "armed when recording began",
             "rearm": "ARMED shown again"}
    for a, b, a_src, b_src in periods:
        clip.events.append(Event("arm", round(a, 2), confidence=1.0 if a_src == "word" else 0.8,
                                 detector=NAME, note=notes[a_src]))
        if b_src != "end":
            clip.events.append(Event("disarm", round(b, 2), confidence={"word": 1.0, "rearm": 0.8}.get(b_src, 0.6),
                                     detector=NAME, note=notes[b_src]))
