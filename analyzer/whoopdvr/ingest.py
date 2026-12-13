"""Step 1: take raw .ts files and make them usable.

- remux .ts -> source.mp4 without re-encoding (goggle DVR timestamps are often broken)
- build a 480p proxy for smooth scrubbing in the browser
- write a starter events.json with probe info
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .events import ClipEvents
from .paths import RAW_DIR, VIDEO_EXTS, clip_dir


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
    """HDZero DVR is widescreen digital; analog DVR is 4:3. Filenames win if they say so."""
    lower = name.lower()
    if "hdz" in lower:
        return "hdzero"
    if "analog" in lower:
        return "analog"
    if width and height:
        return "hdzero" if width / height > 1.5 else "analog"
    return "unknown"


def remux(src: Path, dst: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-fflags", "+genpts",
            "-i", str(src), "-map", "0:v:0", "-map", "0:a?",
            "-c", "copy", "-movflags", "+faststart", str(dst),
        ],
        check=True,
    )


def make_proxy(src: Path, dst: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", str(src),
            "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
            "-g", "15",  # frequent keyframes = snappy seeking
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst),
        ],
        check=True,
    )


def ingest_clip(day: str, raw: Path, force: bool = False) -> Path:
    out = clip_dir(day, raw.stem)
    out.mkdir(parents=True, exist_ok=True)
    source, proxy, events = out / "source.mp4", out / "proxy.mp4", out / "events.json"

    if force or not source.exists():
        remux(raw, source)
    if force or not proxy.exists():
        make_proxy(source, proxy)

    if force or not events.exists():
        info = probe(source)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        num, den = (v.get("avg_frame_rate") or "0/1").split("/")
        ClipEvents(
            day=day,
            clip=raw.stem,
            source=guess_source(v.get("width", 0), v.get("height", 0), raw.name),
            duration=float(info["format"].get("duration", 0)),
            width=v.get("width", 0),
            height=v.get("height", 0),
            fps=float(num) / float(den) if float(den) else 0.0,
        ).save(events)
    return out


def ingest_day(day: str, force: bool = False) -> list[Path]:
    day_dir = RAW_DIR / day
    raws = sorted(p for p in day_dir.iterdir() if p.suffix.lower() in VIDEO_EXTS)
    done = []
    for i, raw in enumerate(raws, 1):
        print(f"[{i}/{len(raws)}] {raw.name}")
        done.append(ingest_clip(day, raw, force=force))
    return done
