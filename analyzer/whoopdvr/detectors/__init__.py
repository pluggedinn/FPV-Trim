"""Each detector reads data/<day>/<clip>/source.mp4 and adds to ClipEvents.

Detectors are independent and can be re-run on their own. trim.py combines
their output into trim_in / trim_out.
"""

from . import analog_noise, audio, crash, gates, motion, osd, trim

# Order matters: trim and crash read what the earlier ones found.
PIPELINE = [
    ("motion", motion.run),
    ("osd", osd.run),
    ("audio", audio.run),
    ("analog_noise", analog_noise.run),
    ("trim", trim.run),
    ("gates", gates.run),
    ("crash", crash.run),
]
