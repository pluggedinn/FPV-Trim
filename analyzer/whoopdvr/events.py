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
    t: float  # seconds from the start of source.mp4
    confidence: float = 1.0
    detector: str = ""  # which detector produced it: osd, motion, audio, ...
    note: str = ""


@dataclass
class Lap:
    index: int
    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class ClipEvents:
    day: str
    clip: str
    source: Source
    duration: float
    width: int
    height: int
    fps: float
    trim_in: float | None = None  # where the useful flying starts
    trim_out: float | None = None  # where it ends
    events: list[Event] = field(default_factory=list)
    laps: list[Lap] = field(default_factory=list)
    signal_quality: float | None = None  # 0..1, analog only
    analyzed: list[str] = field(default_factory=list)  # detectors that have run

    def save(self, path: Path) -> None:
        data = asdict(self)
        data["laps"] = [dict(asdict(l), duration=l.duration) for l in self.laps]
        path.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, path: Path) -> "ClipEvents":
        d = json.loads(path.read_text())
        d["events"] = [Event(**e) for e in d.get("events", [])]
        d["laps"] = [Lap(index=l["index"], start=l["start"], end=l["end"]) for l in d.get("laps", [])]
        return cls(**d)
