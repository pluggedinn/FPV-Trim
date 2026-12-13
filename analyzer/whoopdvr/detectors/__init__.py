"""Detectors turn scan features (scan.py) into events on a ClipEvents.

Each one is run(clip, feats, folder), replaces only its own events, and can be
re-run on its own with `whoopdvr analyze <day> --only <name>`.
"""

from . import crash, gates, motion, osd, trim

# Order matters: later detectors read what earlier ones found.
PER_CLIP = [
    ("osd", osd.run),  # arm / disarm, junk flag
    ("motion", motion.run),  # motion curve, takeoff
    ("trim", trim.run),
    ("crash", crash.run),  # disarm + re-arm after takeoff; TODO: motion-only crashes
]
# Needs the day's track model (track.py), built from all clips after PER_CLIP.
AFTER_TRACK = [
    ("gates", gates.run),  # gate passes -> laps
]
PIPELINE = PER_CLIP + AFTER_TRACK
