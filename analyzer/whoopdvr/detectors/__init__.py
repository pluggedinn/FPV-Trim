"""Detectors turn scan features (scan.py) into events on a ClipEvents.

Each one is run(clip, feats, folder), replaces only its own events, and can be
re-run on its own with `whoopdvr analyze <day> --only <name>`.
"""

from . import crash, gates, motion, osd, trim

# Order matters: later detectors read what earlier ones found.
PIPELINE = [
    ("osd", osd.run),  # arm / disarm, junk flag
    ("motion", motion.run),  # motion curve, takeoff
    ("trim", trim.run),
    ("gates", gates.run),  # TODO: gate passes from a reference frame -> laps
    ("crash", crash.run),  # disarm + re-arm after takeoff; TODO: motion-only crashes
]
