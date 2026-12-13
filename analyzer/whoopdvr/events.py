"""events.json schema. Keep in sync with web/src/lib/types.ts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

EventKind = Literal["arm", "disarm", "race_start", "gate", "crash"]
Source = Literal["hdzero", "analog", "unknown"]


@dataclass
class Event:
    kind: EventKind
    t: float  # seconds from the start of the raw .ts
    confidence: float = 1.0
    detector: str = ""  # which detector produced it: osd, motion, audio, ...
    note: str = ""


@dataclass
class Lap:
    index: int
    start: float
    end: float
    crash: bool = False  # a crash happened during the lap
    estimated: bool = False  # a pass was missed and its time estimated from other anchors

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class ClipEvents:
    day: str
    clip: str
    raw: str  # path of the .ts, relative to the repo root
    source: Source
    duration: float
    width: int
    height: int
    fps: float
    trim_in: float | None = None  # where the useful flying starts
    trim_out: float | None = None  # where it ends
    events: list[Event] = field(default_factory=list)
    laps: list[Lap] = field(default_factory=list)
    junk: bool = False  # no signal, someone else's feed, or never armed
    junk_reason: str = ""
    analyzed: list[str] = field(default_factory=list)  # detectors that have run

    def save(self, path: Path) -> None:
        data = asdict(self)
        data["laps"] = [dict(asdict(l), duration=l.duration) for l in self.laps]
        path.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: Path) -> "ClipEvents":
        d = json.loads(path.read_text())
        d["events"] = [Event(**e) for e in d.get("events", [])]
        d["laps"] = [
            Lap(**{k: v for k, v in l.items() if k != "duration"}) for l in d.get("laps", [])
        ]
        return cls(**d)
