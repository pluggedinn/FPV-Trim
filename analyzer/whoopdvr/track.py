"""Per-day track model for finding laps.

Every heat of a race day flies the same track, so the same spots on it look
the same lap after lap (same gates, same walls, roughly the same line). We
pick a few of those spots, "anchors", from the cleanest heat, and then find
every pass through each anchor in every heat by matching small thumbnails.

Anchors are picked automatically: for each moment of the reference heat we
count how many times that exact view comes back, and keep the moments that
come back on every lap. Anchor A times the laps; the others catch passes A
missed (usually in a lap with a crash, when you're off the usual line).

You can also pick the start/finish gate yourself (web app or `whoopdvr gate`).
The picked gate becomes anchor A and the automatic ones stay as backups.

Saved to data/<day>/track.json (metadata) and track.npy (anchor thumbnails);
a picked gate to gate.json and gate.npy, so rebuilding the track keeps it.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .events import ClipEvents
from .scan import SCAN_FPS

HALF = 3  # an anchor is 7 frames (0.7 s) of flight, not a single frame
SELF_MATCH = 0.6  # similarity for an anchor candidate to count a repeat in its own heat
MATCH = 0.55  # similarity for a pass in any heat
MIN_LAP, MAX_LAP = 5.0, 60.0  # seconds: range searched for the lap period
MIN_GAP = 0.7  # of a lap: two passes of one anchor are at least this far apart
MAX_ANCHORS = 3
MIN_ANCHOR_SPACING = 2.0  # seconds apart on the lap


@dataclass
class Anchor:
    label: str
    clip: str
    t: float
    repeats: int  # passes found in the reference heat
    picked: bool = False  # chosen by hand as the start/finish gate


@dataclass
class Track:
    day: str
    ref_clip: str
    period: float  # typical lap time in seconds
    anchors: list[Anchor] = field(default_factory=list)

    @property
    def min_gap(self) -> float:
        return MIN_GAP * self.period


def descriptors(thumbs: np.ndarray) -> np.ndarray:
    """Blurred, brightness-normalised thumbnails as unit vectors."""
    f = thumbs.astype(np.float32)
    f = np.stack([cv2.GaussianBlur(x, (3, 3), 0) for x in f]) if len(f) else f
    f = f.reshape(len(f), -1)
    f -= f.mean(axis=1, keepdims=True)
    f /= np.linalg.norm(f, axis=1, keepdims=True) + 1e-6
    return f


def window_similarity(D: np.ndarray, R: np.ndarray) -> np.ndarray:
    """How well each 7-frame window of D matches the 7-frame anchor R (-1..1)."""
    S = D @ R.T  # (n, 7)
    n, w = len(D), len(R)
    out = np.full(n, -1.0, dtype=np.float32)
    if n < w:
        return out
    acc = np.zeros(n - w + 1, dtype=np.float32)
    for j in range(w):
        acc += S[j : n - w + 1 + j, j]
    out[HALF : HALF + len(acc)] = acc / w
    return out


def find_peaks(curve: np.ndarray, threshold: float, min_gap: int) -> list[tuple[float, float]]:
    """Strongest peaks at least min_gap frames apart, as (time, score). Peak times
    are refined between frames with a parabola through the top three points."""
    taken: list[int] = []
    for i in np.argsort(curve)[::-1]:
        if curve[i] < threshold:
            break
        if all(abs(int(i) - j) >= min_gap for j in taken):
            taken.append(int(i))
    out = []
    for i in sorted(taken):
        dt = 0.0
        if 0 < i < len(curve) - 1:
            a, b, c = curve[i - 1], curve[i], curve[i + 1]
            denom = a - 2 * b + c
            if denom < 0:
                dt = float(np.clip(0.5 * (a - c) / denom, -0.5, 0.5))
        out.append(((i + dt) / SCAN_FPS, float(curve[i])))
    return out


def flight_window(clip: ClipEvents) -> tuple[float, float] | None:
    """Takeoff to the last disarm: the only part of a clip with laps in it."""
    starts = [e.t for e in clip.events if e.kind == "race_start"]
    ends = [e.t for e in clip.events if e.kind == "disarm"]
    if clip.junk or not starts or not ends or max(ends) <= starts[0]:
        return None
    return starts[0], max(ends)


def _lap_period(Sw: np.ndarray) -> float:
    lags = np.arange(int(MIN_LAP * SCAN_FPS), min(int(MAX_LAP * SCAN_FPS), len(Sw) // 2))
    if len(lags) == 0:
        return 15.0
    profile = np.array([float(np.mean(np.diagonal(Sw, int(k)))) for k in lags])
    p = profile - np.median(profile)
    # Two laps, three laps... repeat about as strongly as one lap, so take the
    # shortest peak that is nearly as strong as the strongest, not the strongest.
    peaks = [i for i in range(1, len(p) - 1) if p[i] >= p[i - 1] and p[i] >= p[i + 1]]
    if not peaks:
        return float(lags[int(np.argmax(p))]) / SCAN_FPS
    strongest = max(p[i] for i in peaks)
    first = min(i for i in peaks if p[i] >= 0.8 * strongest)
    return float(lags[first]) / SCAN_FPS


def build_track(day: str, clips: list[tuple[ClipEvents, dict[str, np.ndarray]]]) -> tuple[Track, np.ndarray] | None:
    # Reference heat: the longest flight with the fewest crashes.
    best = None
    for clip, feats in clips:
        win = flight_window(clip)
        if win is None:
            continue
        crashes = sum(1 for e in clip.events if e.kind == "crash")
        score = (win[1] - win[0]) - 20.0 * crashes
        if best is None or score > best[0]:
            best = (score, clip, feats, win)
    if best is None:
        return None
    _, clip, feats, (t0, t1) = best

    i0, i1 = int(t0 * SCAN_FPS), int(t1 * SCAN_FPS)
    D = descriptors(feats["thumb"][i0:i1])
    S = (D @ D.T).astype(np.float32)
    Sw = cv2.filter2D(S, -1, np.eye(2 * HALF + 1, dtype=np.float32) / (2 * HALF + 1),
                      borderType=cv2.BORDER_CONSTANT)
    period = _lap_period(Sw)
    min_gap = int(MIN_GAP * period * SCAN_FPS)

    # Score every candidate moment by how regularly it comes back: once a lap.
    # A view that shows up twice a lap (the same gates seen from two sides)
    # gives gaps much shorter than a lap and must not win.
    cands = []
    for i in range(HALF, len(D) - HALF, 2):
        peaks = find_peaks(Sw[i], SELF_MATCH, min_gap)
        gaps = np.diff([t for t, _ in peaks])
        regular = int(np.sum((gaps >= 0.8 * period) & (gaps <= 1.6 * period)))
        cands.append((regular, float(np.mean([s for _, s in peaks])), i, peaks))
    cands.sort(key=lambda c: (c[0], c[1]), reverse=True)

    chosen: list[tuple[int, list[tuple[float, float]]]] = []
    chosen_regular = 0
    for n, _, i, peaks in cands:
        if chosen and n < 0.6 * chosen_regular:
            break
        # Skip spots that are just another view of an anchor we already have:
        # any of its passes within MIN_ANCHOR_SPACING of an existing anchor's pass.
        times = [p for p, _ in peaks]
        if any(any(abs(a - b) < MIN_ANCHOR_SPACING for a in times for b in [p for p, _ in other])
               for _, other in chosen):
            continue
        if not chosen:
            chosen_regular = n
        chosen.append((i, peaks))
        if len(chosen) == MAX_ANCHORS:
            break

    anchors = [
        Anchor(label="ABC"[k], clip=clip.clip, t=round(t0 + i / SCAN_FPS, 2), repeats=len(p))
        for k, (i, p) in enumerate(chosen)
    ]
    windows = np.stack([D[i - HALF : i + HALF + 1] for i, _ in chosen])
    return Track(day=day, ref_clip=clip.clip, period=round(period, 2), anchors=anchors), windows


def save_track(folder: Path, track: Track, windows: np.ndarray) -> None:
    """Saves the automatic anchors only; a picked gate is kept in gate.*."""
    keep = [k for k, a in enumerate(track.anchors) if not a.picked]
    d = asdict(track)
    d["anchors"] = [d["anchors"][k] for k in keep]
    (folder / "track.json").write_text(json.dumps(d, indent=2))
    np.save(folder / "track.npy", windows[keep])


def load_track(folder: Path) -> tuple[Track, np.ndarray] | None:
    """The day's track, with the picked gate (if any) as anchor A."""
    meta, win = folder / "track.json", folder / "track.npy"
    if not meta.exists() or not win.exists():
        return None
    d = json.loads(meta.read_text())
    d["anchors"] = [Anchor(**a) for a in d["anchors"]]
    track, windows = Track(**d), np.load(win)
    pick = load_pick(folder)
    if pick:
        anchor, window = pick
        track.anchors.insert(0, anchor)
        windows = np.concatenate([window[None], windows])
    return track, windows


# --- picking the start/finish gate by hand ---------------------------------

def pick_window(feats: dict[str, np.ndarray], t: float) -> np.ndarray | None:
    """The 7-frame anchor centred on time t of a clip."""
    i = int(round(t * SCAN_FPS))
    if i < HALF or i + HALF >= len(feats["thumb"]):
        return None
    return descriptors(feats["thumb"][i - HALF : i + HALF + 1])


def check_pick(clip: ClipEvents, feats: dict[str, np.ndarray], t: float, period: float) -> tuple[int, list[str]]:
    """How often the picked view comes back in its own heat, and what looks wrong."""
    window = pick_window(feats, t)
    win = flight_window(clip)
    if window is None or win is None:
        return 0, ["This clip has no flight to time laps in."]
    warnings = []
    if not win[0] <= t <= win[1]:
        warnings.append("This frame is outside the flight (before takeoff or after landing), "
                        "so it won't match while racing.")
    curve = window_similarity(descriptors(feats["thumb"]), window)
    lo, hi = int(win[0] * SCAN_FPS), int(win[1] * SCAN_FPS)
    curve[:lo] = -1
    curve[hi:] = -1
    # A short gap here, so a view that comes back twice a lap shows up as such.
    times = [x for x, _ in find_peaks(curve, MATCH, int(2.0 * SCAN_FPS))]
    gaps = np.diff(times)
    if len(times) < 2:
        warnings.append("This view only shows up once in this heat, so it can't time laps. "
                        "Try a frame where the gate is bigger and centred.")
    elif float(np.median(gaps)) < 0.6 * period:
        warnings.append(f"This view comes back every {float(np.median(gaps)):.1f}s, more than once a lap "
                        f"(a lap is about {period:.1f}s). It's probably also seen from another spot; "
                        "try a frame closer to the gate.")
    else:
        regular = int(np.sum((gaps >= 0.8 * period) & (gaps <= 1.6 * period)))
        if regular < 0.5 * len(gaps):
            warnings.append(f"Only {regular} of the {len(gaps)} gaps between passes in this heat look "
                            f"like a lap (about {period:.1f}s).")
    return len(times), warnings


def save_pick(folder: Path, clip: str, t: float, window: np.ndarray, repeats: int) -> None:
    (folder / "gate.json").write_text(json.dumps({"clip": clip, "t": round(t, 2), "repeats": repeats}))
    np.save(folder / "gate.npy", window)


def load_pick(folder: Path) -> tuple[Anchor, np.ndarray] | None:
    meta, win = folder / "gate.json", folder / "gate.npy"
    if not meta.exists() or not win.exists():
        return None
    d = json.loads(meta.read_text())
    return Anchor(label="gate", clip=d["clip"], t=d["t"], repeats=d.get("repeats", 0), picked=True), np.load(win)


def clear_pick(folder: Path) -> None:
    for name in ("gate.json", "gate.npy"):
        (folder / name).unlink(missing_ok=True)
