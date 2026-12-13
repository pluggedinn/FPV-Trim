# whoop-dvr

Go through a race day's worth of tiny whoop DVR (HDZero + analog `.ts`) without
watching all of it. The analyzer trims the dead time before takeoff and after
landing, then marks the race start, gate passes, laps and crashes on a timeline.

## Layout

```
raw-dvr/<day>/*.ts      drop a day's footage here (not committed, read directly)
data/<day>/<clip>/      generated: proxy.mp4, scan.npz, motion.json, events.json (not committed)
analyzer/               Python + ffmpeg/OpenCV: ingest and detectors
web/                    Next.js app: day overview, clip player, timeline
```

## Requirements

- ffmpeg / ffprobe (`brew install ffmpeg`)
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
analyzer/.venv/bin/whoopdvr run 2026-12-12       # proxies + scan + detectors (~5 min for a race day)
npm --prefix web run dev                         # open http://localhost:3000
```

`whoopdvr analyze <day>` re-runs only the detectors (seconds; the scan is cached).
Add `--rescan` after changing scan.py, `--only osd,motion` to run some detectors.

## How it works

`scan.py` decodes each clip once at 10 fps and records, per frame: the Betaflight
OSD flight timer (digit templates in `analyzer/whoopdvr/assets/`), whether the
post-disarm STATS screen is up, and how much the picture moved.

| Detector | Finds                                                                 | Status |
| -------- | --------------------------------------------------------------------- | ------ |
| `osd`    | arm (timer starts ticking), disarm (STATS screen), junk clips         | done   |
| `motion` | motion curve for the timeline; takeoff = 2 s of motion while armed    | done   |
| `trim`   | takeoff - 1 s to final disarm + 1.5 s                                 | done   |
| `crash`  | disarm + re-arm after takeoff                                          | done   |
| `crash`  | crashes without a disarm (bounce and keep going)                       | todo   |
| `gates`  | gate passes from a reference frame you pick → laps                     | todo   |

Assumes the HDZero goggle DVR with the Betaflight OSD timer in its default
bottom-left spot. The goggle shifts the OSD by a few pixels over time; the scan
follows it.

The `events.json` format is defined in `analyzer/whoopdvr/events.py` and mirrored
in `web/src/lib/types.ts`.
