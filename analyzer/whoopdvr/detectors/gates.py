"""Find gate passes by matching frames against a reference gate frame you pick once per track.

Adds 'gate' events and builds laps from consecutive passes."""

from pathlib import Path

import numpy as np

from ..events import ClipEvents


def run(clip: ClipEvents, feats: dict[str, np.ndarray], folder: Path) -> None:
    # TODO: not implemented yet
    pass
