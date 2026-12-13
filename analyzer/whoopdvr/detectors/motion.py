"""Motion per second (frame differencing). Low motion = sitting on the pad or down after a crash.

Writes a motion curve to motion.json next to events.json so the timeline can draw it."""

from pathlib import Path

from ..events import ClipEvents


def run(clip: ClipEvents, folder: Path) -> None:
    # TODO: not implemented yet
    pass
