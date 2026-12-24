"""Finding the videos in a folder and making a small copy of each.

The 480p H.264 copy plays in any browser (the originals are often HEVC), and
is what the analyzer reads, since it decodes several times faster.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Callable

from .paths import VIDEO_EXTS


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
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


@lru_cache(maxsize=1)
def _encoders() -> list[list[str]]:
    """H.264 encoder settings to try, fastest first."""
    software = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-pix_fmt", "yuv420p"]
    if sys.platform != "darwin":
        return [software]
    # Apple's hardware encoder, with software as the fallback.
    return [["-c:v", "h264_videotoolbox", "-b:v", "2M"], software]


def make_proxy(src: Path, dst: Path, on_percent: Callable[[int], None] | None = None) -> None:
    length = float(probe(src)["format"].get("duration", 0)) or 0.1
    part = dst.with_name("proxy.part.mp4")  # a cancelled run must not leave a half file
    error = ""
    for encoder in _encoders():
        # Frequent keyframes (-g 15) keep seeking snappy.
        with tempfile.TemporaryFile("w+", errors="replace") as errors:
            run = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1",
                 "-i", str(src), "-map", "0:v:0", "-map", "0:a?",
                 "-vf", "scale=-2:480", *encoder, "-g", "15",
                 "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(part)],
                stdout=subprocess.PIPE, stderr=errors, text=True,
            )
            last = 0
            for line in run.stdout:
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and value.isdigit() and on_percent:
                    percent = min(99, int(int(value) / 1e4 / length))
                    if percent > last:
                        last = percent
                        on_percent(percent)
            if run.wait() == 0:
                part.replace(dst)
                return
            errors.seek(0)
            lines = errors.read().strip().splitlines()
            error = lines[-1] if lines else "ffmpeg failed"
    part.unlink(missing_ok=True)
    raise RuntimeError(f"couldn't make the preview copy: {error}")


def videos(folder: Path) -> list[Path]:
    """One file per clip: a .ts and its .mp4 copy are the same flight."""
    found = [p for p in folder.iterdir()
             if p.is_file() and p.suffix.lower() in VIDEO_EXTS and not p.name.startswith(".")]
    clips: dict[str, Path] = {}
    for p in sorted(found, key=lambda p: VIDEO_EXTS.index(p.suffix.lower())):
        clips.setdefault(p.stem, p)
    return sorted(clips.values())
