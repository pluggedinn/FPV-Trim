"""Step 1: make raw recordings reviewable.

The raw files are read directly (their timestamps are fine), so the only thing
ingest writes is a 480p H.264 proxy for smooth scrubbing in the browser and a
starter events.json with probe info.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .events import ClipEvents
from .paths import RAW_DIR, ROOT, VIDEO_EXTS, clip_dir


def probe(path: Path) -> dict:
    out = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(path),
        ],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)


def guess_source(width: int, height: int, name: str) -> str:
    """HDZero goggle DVR is 1280x720; analog DVR is SD. Filenames win if they say so."""
    lower = name.lower()
    if "hdz" in lower:
        return "hdzero"
    if "analog" in lower:
        return "analog"
    if width and height:
        return "hdzero" if height >= 720 else "analog"
    return "unknown"


def make_proxy(src: Path, dst: Path) -> None:
    # Hardware H.264 encode on the Mac. Frequent keyframes (-g 15) keep seeking snappy.
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-map", "0:v:0", "-map", "0:a?",
            "-vf", "scale=-2:480", "-c:v", "h264_videotoolbox", "-b:v", "2M", "-g", "15",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst),
        ],
        check=True,
    )


def ingest_clip(day: str, raw: Path, force: bool = False) -> Path:
    out = clip_dir(day, raw.stem)
    out.mkdir(parents=True, exist_ok=True)
    proxy, events = out / "proxy.mp4", out / "events.json"

    if force or not proxy.exists():
        make_proxy(raw, proxy)

    if force or not events.exists():
        info = probe(raw)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        num, den = (v.get("avg_frame_rate") or "0/1").split("/")
        ClipEvents(
            day=day,
            clip=raw.stem,
            raw=str(raw.relative_to(ROOT)),
            source=guess_source(v.get("width", 0), v.get("height", 0), raw.name),
            # From the proxy: some recordings end with a stray frame stamped minutes
            # later, which makes the raw file claim to be much longer than it is.
            duration=float(probe(proxy)["format"].get("duration", 0)),
            width=v.get("width", 0),
            height=v.get("height", 0),
            fps=float(num) / float(den) if float(den) else 0.0,
        ).save(events)
    return out


def raw_clips(day: str) -> list[Path]:
    """One file per clip: a .ts and its .mp4 copy are the same flight."""
    found = [p for p in (RAW_DIR / day).iterdir()
             if p.suffix.lower() in VIDEO_EXTS and not p.name.startswith(".")]
    clips: dict[str, Path] = {}
    for p in sorted(found, key=lambda p: VIDEO_EXTS.index(p.suffix.lower())):
        clips.setdefault(p.stem, p)
    return sorted(clips.values())


def ingest_day(day: str, force: bool = False) -> list[Path]:
    raws = raw_clips(day)
    done = []
    for i, raw in enumerate(raws, 1):
        print(f"[{i}/{len(raws)}] {raw.name}")
        done.append(ingest_clip(day, raw, force=force))
    return done
