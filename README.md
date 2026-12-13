# whoop-dvr

Go through a race day's worth of tiny whoop DVR (HDZero + analog `.ts`) without
watching all of it. The analyzer trims the dead time before takeoff and after
landing, then marks the race start, gate passes, laps and crashes on a timeline.

## Layout

```
raw-dvr/<day>/*.ts      drop a day's footage here (not committed, read directly)
data/<day>/<clip>/      generated: proxy.mp4, scan.npz, motion.json, events.json (not committed)
data/<day>/track.*      generated: the day's lap anchors (not committed)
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
Add `--rescan` after changing scan.py, `--only osd,motion` to run some detectors,
`--retrack` to pick the lap anchors again.

## How it works

`scan.py` decodes each clip once at 10 fps and records, per frame: the Betaflight
OSD flight timer (digit templates in `analyzer/whoopdvr/assets/`), whether the
post-disarm STATS screen is up, how much the picture moved, and a 24x18 colour
thumbnail.

| Detector | Finds                                                                 | Status |
| -------- | --------------------------------------------------------------------- | ------ |
| `osd`    | arm (timer starts ticking), disarm (STATS screen or timer stops), junk | done   |
| `motion` | motion curve for the timeline; takeoff = 2 s of motion while armed    | done   |
| `trim`   | takeoff - 1 s to final disarm + 1.5 s                                 | done   |
| `crash`  | disarm + re-arm after takeoff                                          | done   |
| `crash`  | crashes without a disarm (bounce and keep going)                       | todo   |
| `gates`  | passes through the day's lap anchor → laps (see below)                | done   |

### Laps

Every heat of a day flies the same track, so `track.py` picks a few spots on it
that look the same every lap ("anchors") from the cleanest heat, by finding the
moments whose view comes back once per lap. Every pass through anchor A is a
gate event; the time between two is a lap. Other anchors catch passes A missed
(those laps are marked estimated). Laps with a crash or an estimate are shown
but not ranked. Lap times are good to about ±0.1 s (10 fps scan, refined
between frames).

Anchor A is wherever the footage repeats best, not necessarily the official
start/finish gate. Lap durations are the same either way.

Assumes the HDZero goggle DVR with the Betaflight OSD timer in its default
bottom-left spot. The goggle shifts the OSD by a few pixels over time; the scan
follows it.

The `events.json` format is defined in `analyzer/whoopdvr/events.py` and mirrored
in `web/src/lib/types.ts`.
