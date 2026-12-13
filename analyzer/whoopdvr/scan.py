"""One decode pass per clip that records cheap per-frame features.

Every detector works from these features instead of decoding the video again,
so tuning a detector takes seconds instead of minutes.

Features at SCAN_FPS (saved to data/<day>/<clip>/scan.npz):
    t          time in seconds from the start of the .ts
    timer      Betaflight OSD flight timer in seconds, -1 if not readable
    timer_conf worst digit match score for that read (0..1)
    icon       match score of the timer's drone icon (OSD visible and in place)
    stats      match score of the "STATS" header Betaflight shows after every disarm
    motion     mean absolute difference vs the previous frame (0..255)
    thumb      24x18 RGB thumbnail of the camera picture (lap matching, see track.py)
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

SCAN_FPS = 10
W, H = 1280, 720

ASSETS = Path(__file__).parent / "assets"

# The flight timer: a drone icon followed by "MM:SS" on a 24 px character grid.
# The goggle shifts the whole OSD by a few pixels over time (burn-in protection),
# so we find the icon in a search window and read the digits relative to it.
ICON = np.load(ASSETS / "bf_timer_icon.npy")  # 30x26, top-left at (159, 535) when unshifted
DIGITS = np.load(ASSETS / "bf_digits.npy").astype(np.float32) / 255  # 10 x 26x22, index = digit
ICON_SEARCH = (505, 600, 130, 220)  # y0, y1, x0, x1
DIGIT_CELLS = [27, 51, 99, 123]  # x offsets from the icon origin: M M : S S
DIGIT_Y = 2
DIGIT_W, DIGIT_H = DIGITS.shape[2], DIGITS.shape[1]

ICON_MIN = 0.6  # icon match score to trust the timer position
GLYPH_THRESHOLD = 200  # OSD text is white with a dark outline

# "STATS" header of the post-disarm stats screen, matched on thresholded pixels
# so whatever is behind the text doesn't matter.
STATS = (np.load(ASSETS / "bf_stats_header.npy") > GLYPH_THRESHOLD).astype(np.float32)
STATS_SEARCH = (225, 300, 560, 750)

# 4:3 camera picture inside the 16:9 frame; motion and thumbnails only look in here.
PICTURE = (0, H, 160, 1118)
THUMB = (24, 18)


@dataclass
class TimerRead:
    icon: float
    seconds: int
    conf: float


def _match_digit(cell: np.ndarray) -> tuple[int, float]:
    glyph = (cell > GLYPH_THRESHOLD).astype(np.float32)
    # 1 - mean absolute difference: 1.0 is a perfect match.
    scores = 1 - np.abs(DIGITS - glyph).mean(axis=(1, 2))
    d = int(scores.argmax())
    return d, float(scores[d])


def read_timer(gray: np.ndarray) -> TimerRead:
    y0, y1, x0, x1 = ICON_SEARCH
    res = cv2.matchTemplate(gray[y0:y1, x0:x1], ICON, cv2.TM_CCOEFF_NORMED)
    _, icon, _, loc = cv2.minMaxLoc(res)
    if icon < ICON_MIN:
        return TimerRead(icon, -1, 0.0)
    ox, oy = x0 + loc[0], y0 + loc[1]
    digits, confs = [], []
    for cx in DIGIT_CELLS:
        cell = gray[oy + DIGIT_Y : oy + DIGIT_Y + DIGIT_H, ox + cx : ox + cx + DIGIT_W]
        if cell.shape != (DIGIT_H, DIGIT_W):
            return TimerRead(icon, -1, 0.0)
        d, c = _match_digit(cell)
        digits.append(d)
        confs.append(c)
    m1, m2, s1, s2 = digits
    if s1 > 5:  # tens of seconds can't be 6-9
        return TimerRead(icon, -1, min(confs))
    return TimerRead(icon, (m1 * 10 + m2) * 60 + s1 * 10 + s2, min(confs))


def stats_score(gray: np.ndarray) -> float:
    y0, y1, x0, x1 = STATS_SEARCH
    win = (gray[y0:y1, x0:x1] > GLYPH_THRESHOLD).astype(np.float32)
    if win.max() == 0:
        return 0.0
    res = cv2.matchTemplate(win, STATS, cv2.TM_CCOEFF_NORMED)
    return float(res.max())


def scan_clip(ts_path: Path, out_path: Path) -> dict[str, np.ndarray]:
    # Full-range YUV: the Y plane is exactly the gray image the OSD templates were
    # made from, and the whole buffer gives us colour for the thumbnails.
    proc = subprocess.Popen(
        [
            "ffmpeg", "-v", "error", "-i", str(ts_path),
            "-vf", f"fps={SCAN_FPS}", "-pix_fmt", "yuvj420p", "-f", "rawvideo", "-",
        ],
        stdout=subprocess.PIPE,
    )
    assert proc.stdout
    frame_bytes = W * H * 3 // 2
    rows: list[tuple[float, int, float, float, float, float]] = []
    thumbs: list[np.ndarray] = []
    prev = None
    py0, py1, px0, px1 = PICTURE
    i = 0
    while True:
        buf = proc.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        yuv = np.frombuffer(buf, np.uint8).reshape(H * 3 // 2, W)
        gray = yuv[:H]
        rgb = cv2.cvtColor(yuv, cv2.COLOR_YUV2RGB_I420)
        thumbs.append(cv2.resize(rgb[py0:py1, px0:px1], THUMB, interpolation=cv2.INTER_AREA))
        small = cv2.resize(gray[py0:py1, px0:px1], (160, 120), interpolation=cv2.INTER_AREA)
        motion = 0.0 if prev is None else float(cv2.absdiff(small, prev).mean())
        prev = small
        tr = read_timer(gray)
        rows.append((i / SCAN_FPS, tr.seconds, tr.conf, tr.icon, motion, stats_score(gray)))
        i += 1
    proc.wait()

    a = np.array(rows, dtype=np.float32).reshape(-1, 6)
    feats = {
        "t": a[:, 0],
        "timer": a[:, 1].astype(np.int32),
        "timer_conf": a[:, 2],
        "icon": a[:, 3],
        "motion": a[:, 4],
        "stats": a[:, 5],
        "thumb": np.array(thumbs, dtype=np.uint8).reshape(-1, THUMB[1], THUMB[0], 3),
    }
    np.savez_compressed(out_path, **feats)
    return feats


def load_scan(path: Path) -> dict[str, np.ndarray]:
    with np.load(path) as z:
        return {k: z[k] for k in z.files}
