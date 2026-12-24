"""Reads the text on screen, with no font or position settings.

Text recognition is the slow part, so it only looks where it has to:

1. A full read of one frame every LOCATE_EVERY seconds finds where the timers
   are (anything shaped like MM:SS).
2. Then, on every sample, only those spots and the middle of the screen (where
   "ARMED" and the stats screen appear) are read.

Searching for text costs far more than reading it, and reading more than doing
neither, so it searches only when it has to:

- a timer is re-read in the same box for as long as it reads as a time;
- the middle is left alone while a timer is visibly counting on screen (you're
  still armed), and looked at the moment the timer disappears;
- an unchanged middle keeps its last result;
- "ARMED" or the stats screen already found is just re-read in its box.
"""

from __future__ import annotations

import re
import unicodedata

import cv2
import numpy as np

# The reader is given frames as if they were this size, whatever the recording's.
W, H = 1280, 720
# M:SS or MM:SS at the end. An icon in front is often read as an extra digit.
TIME = re.compile(r"(\d?\d):([0-5]\d)$")

LOCATE_EVERY = 8.0  # seconds
MAX_SPOTS = 3
ENOUGH_VALUES = 3  # different times seen at one spot: it's a timer, stop searching
PATCH_W, PATCH_H = 180, 60  # around a timer spot
SEARCH_PATCH_EVERY = 4.0  # seconds between searches for a timer that isn't there
MIDDLE = (0.25, 0.75, 0.25, 0.75)  # x0, x1, y0, y1 of the frame
MIDDLE_SCALE = 0.75
WHILE_TICKING = 4.0  # seconds between looks at the middle while a timer counts
CHANGED = 14  # grey levels, averaged over a 20x20 block, that count as a change
# Messages worth keeping an eye on once found.
MESSAGE = re.compile(r"^\W*ARMED\W*$|DISARM|STATS|TOTALARM|TOTALFLIGHT")

Item = list  # [text, x, y], x and y as 0..1 of the frame

_engine = None


def _reader():
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR

        _engine = RapidOCR(params={
            "Global.log_level": "error",
            "Global.use_cls": False,  # OSD text is never upside down
            "Det.limit_type": "max",
            "Det.limit_side_len": 640,
            # One clip per CPU core beats several threads per clip.
            "EngineConfig.onnxruntime.intra_op_num_threads": 1,
        })
    return _engine


def normalise(text: str) -> str:
    """Full-width characters to ASCII, no spaces, upper case."""
    return unicodedata.normalize("NFKC", text).replace(" ", "").upper()


def _find(image: np.ndarray, ox: int = 0, oy: int = 0, scale: float = 1.0) -> list[tuple[str, tuple]]:
    """Find and read all text in an image cut from the frame at (ox, oy)."""
    result = _reader()(image, use_det=True, use_cls=False, use_rec=True)
    if result.txts is None:
        return []
    found = []
    for text, box in zip(result.txts, result.boxes):
        x0, y0 = box.min(axis=0) / scale
        x1, y1 = box.max(axis=0) / scale
        found.append((normalise(text), (ox + x0, oy + y0, ox + x1, oy + y1)))
    return found


def _item(text: str, box: tuple) -> Item:
    x0, y0, x1, y1 = box
    return [text, round(float(x0 + x1) / 2 / W, 3), round(float(y0 + y1) / 2 / H, 3)]


def _read_box(frame: np.ndarray, box: tuple) -> str:
    """Read one line of text whose position is already known (much faster)."""
    x0, y0, x1, y1 = (int(v) for v in box)
    crop = frame[max(0, y0 - 2) : y1 + 2, max(0, x0 - 2) : x1 + 2]
    result = _reader()(crop, use_det=False, use_cls=False, use_rec=True)
    return normalise(result.txts[0]) if result.txts else ""


def find_timers(frames) -> list[tuple[float, float]]:
    """Centres of MM:SS elements, from full reads of a few frames. Ones whose
    value changes are timers; a fixed label like "R:8:25" never does."""
    spots: list[tuple[float, float, set]] = []
    for frame in frames:
        for text, (x0, y0, x1, y1) in _find(frame):
            m = TIME.search(text)
            if not m:
                continue
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            for sx, sy, values in spots:
                if abs(sx - cx) < 50 and abs(sy - cy) < 25:
                    values.add(m[0])
                    break
            else:
                spots.append((cx, cy, {m[0]}))
        # The stats screen lists times too, so only trust spots outside the middle.
        if any(len(v) >= ENOUGH_VALUES and not _in_middle(x, y) for x, y, v in spots):
            break
    outside = [s for s in spots if not _in_middle(s[0], s[1])]
    moving = [s for s in outside if len(s[2]) > 1]
    chosen = sorted(moving or outside, key=lambda s: -len(s[2]))[:MAX_SPOTS]
    return [(float(x), float(y)) for x, y, _ in chosen]


def _in_middle(x: float, y: float) -> bool:
    return MIDDLE[0] * W < x < MIDDLE[1] * W and MIDDLE[2] * H < y < MIDDLE[3] * H


class ClipReader:
    """Feed it the frames of one clip in order; it returns the text of each."""

    def __init__(self, spots: list[tuple[float, float]]):
        self.spots = spots
        self.boxes: list[tuple | None] = [None] * len(spots)
        self.searched = [-1e9] * len(spots)
        self.last: list[tuple[float, int] | None] = [None] * len(spots)
        self.ticked = [-1e9] * len(spots)  # when each timer last visibly counted
        self.looked = -1e9  # when the middle was last checked
        self.seen: np.ndarray | None = None  # the middle as last read
        self.found: list[tuple[str, tuple]] = []  # and what was in it

    def _timer(self, frame: np.ndarray, i: int, t: float) -> list[tuple[str, tuple]]:
        box = self.boxes[i]
        if box is not None:
            text = _read_box(frame, box)
            if TIME.search(text):
                return [(text, box)]
        if t - self.searched[i] < SEARCH_PATCH_EVERY:
            return []
        cx, cy = self.spots[i]
        x0 = int(min(max(cx - PATCH_W / 2, 0), W - PATCH_W))
        y0 = int(min(max(cy - PATCH_H / 2, 0), H - PATCH_H))
        patch = frame[y0 : y0 + PATCH_H, x0 : x0 + PATCH_W]
        # Neither size suits every font: enlarging splits thin analog digits apart.
        for scale in (1, 2):
            image = patch if scale == 1 else cv2.resize(patch, None, fx=scale, fy=scale)
            times = [(s, b) for s, b in _find(image, x0, y0, scale) if TIME.search(s)]
            if times:
                break
        if times:
            self.boxes[i] = times[0][1]  # keep the old box otherwise: it usually comes back
        else:
            self.searched[i] = t
        return times

    def _middle(self, frame: np.ndarray) -> list[tuple[str, tuple]]:
        x0, x1 = int(MIDDLE[0] * W), int(MIDDLE[1] * W)
        y0, y1 = int(MIDDLE[2] * H), int(MIDDLE[3] * H)
        middle = cv2.resize(frame[y0:y1, x0:x1], None, fx=MIDDLE_SCALE, fy=MIDDLE_SCALE)
        gray = middle[:, :, 0]
        if self.seen is not None:
            diff = cv2.absdiff(gray, self.seen)
            blocks = cv2.resize(diff, (diff.shape[1] // 20, diff.shape[0] // 20), interpolation=cv2.INTER_AREA)
            if blocks.max() < CHANGED:
                return self.found
        messages = [(s, b) for s, b in self.found if MESSAGE.search(s)]
        if messages:
            text = _read_box(frame, messages[0][1])
            if MESSAGE.search(text):
                self.seen = gray
                return self.found
        self.seen = gray
        self.found = _find(middle, x0, y0, MIDDLE_SCALE)
        return self.found

    def read(self, frame: np.ndarray, t: float) -> list[Item]:
        items: list[Item] = []
        counting = False
        for i in range(len(self.spots)):
            found = self._timer(frame, i, t)
            items += [_item(text, box) for text, box in found]
            if not found:
                continue
            m = TIME.search(found[0][0])
            value = int(m[1]) * 60 + int(m[2])
            previous = self.last[i]
            if previous is None or value != previous[1]:
                if previous and 0 < value - previous[1] <= t - previous[0] + 1.5:
                    self.ticked[i] = t
                self.last[i] = (t, value)  # when the value last changed
            counting = counting or t - self.ticked[i] <= 1.0

        if not counting or t - self.looked >= WHILE_TICKING:
            self.looked = t
            items += [_item(text, box) for text, box in self._middle(frame)]
        return items
