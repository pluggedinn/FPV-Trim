"""Read the burned-in Betaflight OSD with OCR: ARMED/DISARMED text, flight timer, voltage.

Adds 'arm' and 'disarm' events. This is the most reliable trim signal."""

from pathlib import Path

from ..events import ClipEvents


def run(clip: ClipEvents, folder: Path) -> None:
    # TODO: not implemented yet
    pass
