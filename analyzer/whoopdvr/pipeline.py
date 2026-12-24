"""Everything for one clip: preview copy, reading it, running the detectors.

Reading is the slow part and is cached; the detectors take milliseconds and
run every time. `emit` receives progress messages (plain dicts) as it goes.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .detectors import PIPELINE
from .events import ClipEvents
from .ingest import guess_source, make_proxy, probe
from .scan import load_features, scan_clip

LIVE_EVERY = 10.0  # seconds of video between "found so far" messages


def _new_clip(video: Path, proxy: Path, day: str) -> ClipEvents:
    info = probe(video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    return ClipEvents(
        day=day,
        clip=video.stem,
        raw=video.name,
        source=guess_source(v.get("width", 0), v.get("height", 0), video.name),
        # From the proxy: some recordings end with a stray frame stamped minutes
        # later, which makes the original claim to be much longer than it is.
        duration=float(probe(proxy)["format"].get("duration", 0)),
        width=v.get("width", 0),
        height=v.get("height", 0),
        fps=float(num) / float(den) if float(den) else 0.0,
    )


def detect(clip: ClipEvents, feats: dict, folder: Path | None, only: set[str] | None = None) -> None:
    for name, run in PIPELINE:
        if only and name not in only:
            continue
        run(clip, feats, folder)
        if name not in clip.analyzed:
            clip.analyzed.append(name)
    clip.events.sort(key=lambda e: e.t)


def _found(clip: ClipEvents) -> list[dict]:
    return [{"kind": e.kind, "t": e.t} for e in clip.events]


def process_clip(
    video: Path, out: Path, day: str, emit: Callable[[dict], None],
    force: bool = False, rescan: bool = False, only: set[str] | None = None,
) -> None:
    name = video.stem
    out.mkdir(parents=True, exist_ok=True)
    proxy, events = out / "proxy.mp4", out / "events.json"

    if force or not proxy.exists():
        emit({"type": "clip", "clip": name, "stage": "preview"})
        make_proxy(video, proxy, lambda percent: emit({"type": "progress", "clip": name, "percent": percent}))
        rescan = True

    if force or not events.exists():
        clip = _new_clip(video, proxy, day)
    else:
        clip = ClipEvents.load(events)

    cached = not rescan and (out / "scan.npz").exists() and (out / "ocr.json").exists()
    if not cached:
        emit({"type": "clip", "clip": name, "stage": "reading", "duration": clip.duration})
        next_live = LIVE_EVERY

        def progress(seconds: float, partial: Callable[[], dict]) -> None:
            nonlocal next_live
            emit({"type": "progress", "clip": name,
                  "percent": min(99, int(100 * seconds / max(clip.duration, 0.1)))})
            if seconds >= next_live:
                next_live = seconds + LIVE_EVERY
                so_far = ClipEvents(**{**vars(clip), "duration": seconds, "events": [], "analyzed": []})
                detect(so_far, partial(), None)
                emit({"type": "found", "clip": name, "events": _found(so_far)})

        scan_clip(proxy, out, progress)

    detect(clip, load_features(out), out, only)
    clip.save(events)
    emit({
        "type": "clip", "clip": name, "stage": "done", "cached": cached,
        "junk": clip.junk, "junk_reason": clip.junk_reason,
        "duration": clip.duration, "trim_in": clip.trim_in, "trim_out": clip.trim_out,
        "events": _found(clip),
    })
