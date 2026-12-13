# whoop-dvr

Go through a race day's worth of tiny whoop DVR (HDZero + analog `.ts`) without
watching all of it. The analyzer trims the dead time before takeoff and after
landing, then marks the race start, gate passes, laps and crashes on a timeline.

## Layout

```
raw-dvr/<day>/*.ts      drop a day's footage here (not committed)
data/<day>/<clip>/      generated: source.mp4, proxy.mp4, events.json (not committed)
analyzer/               Python + ffmpeg/OpenCV: ingest and detectors
web/                    Next.js app: day overview, clip player, timeline
```

## Requirements

- ffmpeg / ffprobe (`brew install ffmpeg`)
- tesseract for OSD reading (`brew install tesseract`)
- Python 3.10+
- Node 20.9+

## Setup

```bash
cd analyzer && python3 -m venv .venv && .venv/bin/pip install -e .
cd ../web && npm install
```

## Use

```bash
# 1. copy a day's footage into raw-dvr/2026-12-12/
analyzer/.venv/bin/whoopdvr ingest 2026-12-12     # remux + 480p proxy + events.json
analyzer/.venv/bin/whoopdvr analyze 2026-12-12    # run detectors (add --only osd,motion)
npm --prefix web run dev                          # open http://localhost:3000
```

## Detectors

| Detector       | Finds                                         | Status |
| -------------- | --------------------------------------------- | ------ |
| `motion`       | per-second motion curve, idle stretches        | todo   |
| `osd`          | ARMED / DISARMED, flight timer via OCR         | todo   |
| `audio`        | race director start tones → race start         | todo   |
| `analog_noise` | snow / breakup, signal quality score (analog)  | todo   |
| `trim`         | combines the above into trim in / out          | todo   |
| `gates`        | gate passes from a reference frame → laps      | todo   |
| `crash`        | crashes: impact + stillness, flip, mid-run disarm | todo |

The `events.json` format is defined in `analyzer/whoopdvr/events.py` and mirrored
in `web/src/lib/types.ts`.
