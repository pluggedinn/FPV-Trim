"""One decode pass per clip that records everything the detectors need.

It reads the 480p preview, not the original: it decodes several times faster
and the OSD is just as readable. Saved to the clip's results folder:

    scan.npz   at SCAN_FPS: t (seconds from the start) and motion (mean
               absolute difference vs the previous frame, 0..255)
    ocr.json   at OCR_FPS: the text on screen and where it is (see ocr.py)
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Callable, Iterator

import cv2
import numpy as np

from .ocr import H, LOCATE_EVERY, W, ClipReader, find_timers

SCAN_FPS = 10
OCR_FPS = 2  # "ARMED" stays up for about a second or more
EVERY = SCAN_FPS // OCR_FPS


def _frames(video: Path, fps: float) -> Iterator[np.ndarray]:
    """Gray frames of the video, 854x480."""
    w, h = 854, 480
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(video), "-an", "-vf", f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
         "-pix_fmt", "gray", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE,
    )
    assert proc.stdout
    try:
        while True:
            buf = proc.stdout.read(w * h)
            if len(buf) < w * h:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w)
    finally:  # the caller may stop early
        proc.kill()
        proc.wait()


def _for_reading(gray: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(cv2.resize(gray, (W, H), interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR)


def scan_clip(video: Path, folder: Path, on_progress: Callable | None = None) -> None:
    """on_progress(seconds_read, partial) is called as it goes; partial() gives
    the features read so far, shaped like load_features()."""
    spots = find_timers(_for_reading(f) for f in _frames(video, 1 / LOCATE_EVERY))
    reader = ClipReader(spots)

    motion: list[float] = []
    text: list[list] = []
    prev = None

    def features() -> dict:
        t = np.arange(len(motion), dtype=np.float32) / SCAN_FPS
        return {"t": t, "motion": np.array(motion, dtype=np.float32), "text": text, "fps": OCR_FPS}

    for i, gray in enumerate(_frames(video, SCAN_FPS)):
        small = cv2.resize(gray, (160, 90), interpolation=cv2.INTER_AREA).astype(np.int16)
        motion.append(0.0 if prev is None else float(np.abs(small - prev).mean()))
        prev = small
        if i % EVERY == 0:
            text.append(reader.read(_for_reading(gray), i / SCAN_FPS))
            if on_progress and len(text) % 4 == 0:
                on_progress(i / SCAN_FPS, features)
    if not motion:
        raise RuntimeError(f"ffmpeg could not decode {video}")

    f = features()
    # Written whole or not at all, so a cancelled run is never mistaken for done.
    np.savez_compressed(folder / "scan.part.npz", t=f["t"], motion=f["motion"])
    (folder / "scan.part.npz").replace(folder / "scan.npz")
    (folder / "ocr.part.json").write_text(
        json.dumps({"fps": OCR_FPS, "frames": text}, separators=(",", ":")))
    (folder / "ocr.part.json").replace(folder / "ocr.json")


def load_features(folder: Path) -> dict:
    """What the detectors work from."""
    with np.load(folder / "scan.npz") as z:
        features = {k: z[k] for k in z.files}
    ocr = json.loads((folder / "ocr.json").read_text())
    return {**features, "text": ocr["frames"], "fps": ocr["fps"]}
