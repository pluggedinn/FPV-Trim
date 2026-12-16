"""Still frames of every gate pass, so you can see at a glance that they are
all the same gate.

Writes data/<day>/passes/: anchor.jpg (the frame the laps are timed at),
<clip>_<n>.jpg for each pass, and passes.json listing them.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import cv2

from .events import ClipEvents
from .track import Track

SIZE = (192, 144)
# The 4:3 picture inside the 16:9 frame, as fractions of the width (x 160-1118 of 1280).
PIC_X = (160 / 1280, 1118 / 1280)


def _frame(cap: cv2.VideoCapture, t: float):
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, f = cap.read()
    if not ok:
        return None
    w = f.shape[1]
    f = f[:, int(PIC_X[0] * w) : int(PIC_X[1] * w)]
    return cv2.resize(f, SIZE, interpolation=cv2.INTER_AREA)


def write_pass_frames(day_dir: Path, clips: list[ClipEvents], track: Track) -> None:
    out = day_dir / "passes"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    a = track.anchors[0]
    manifest: dict = {
        "anchor": {"clip": a.clip, "t": a.t, "picked": a.picked, "file": None},
        "period": track.period,
        "clips": [],
    }
    cap = cv2.VideoCapture(str(day_dir / a.clip / "proxy.mp4"))
    f = _frame(cap, a.t)
    cap.release()
    if f is not None:
        cv2.imwrite(str(out / "anchor.jpg"), f, [cv2.IMWRITE_JPEG_QUALITY, 85])
        manifest["anchor"]["file"] = "anchor.jpg"

    for clip in clips:
        gates = [e for e in clip.events if e.kind == "gate"]
        if clip.junk or not gates:
            continue
        cap = cv2.VideoCapture(str(day_dir / clip.clip / "proxy.mp4"))
        entries = []
        for n, e in enumerate(gates, 1):
            f = _frame(cap, e.t)
            name = f"{clip.clip}_{n}.jpg"
            if f is not None:
                cv2.imwrite(str(out / name), f, [cv2.IMWRITE_JPEG_QUALITY, 80])
            entries.append({"t": e.t, "score": e.confidence, "estimated": e.note.startswith("estimated"),
                            "file": name if f is not None else None})
        cap.release()
        manifest["clips"].append({"clip": clip.clip, "passes": entries})
    (out / "passes.json").write_text(json.dumps(manifest, indent=1))
