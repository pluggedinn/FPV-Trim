# whoop-dvr

Go through a day's worth of FPV DVR (racing or freestyle) without watching all of
it. The analyzer finds the dead time before takeoff and after landing, and marks
arm, takeoff, crashes and disarm on a timeline.

## Layout

```
raw-dvr/<day>/          drop a day's .ts, .mp4 or .mov here (not committed, read directly)
data/<day>/<clip>/      generated: proxy.mp4, scan.npz, ocr.json, motion.json, events.json (not committed)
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
analyzer/.venv/bin/whoopdvr run 2026-12-12       # proxies + scan + detectors (a few minutes for a day of packs)
npm --prefix web run dev                         # open http://localhost:3000
```

`whoopdvr analyze <day>` re-runs only the detectors (seconds; the scan is cached).
Add `--rescan` after changing scan.py or ocr.py, `--only osd,motion` to run some
detectors.

On a clip's page, **Export trimmed clip** downloads just the trimmed part as an
`.mp4` in the original quality (copied, not re-encoded).

## How it works

Each clip is read once, and the results are cached:

- `scan.py`: how much the picture moves, at 10 fps.
- `ocr.py`: the timer and the messages in the middle of the screen, at 2 fps, with [RapidOCR](https://github.com/RapidAI/RapidOCR)
  (a small neural network that runs locally). No font or OSD layout to set up.

| Detector | Finds                                                                   | Status |
| -------- | ----------------------------------------------------------------------- | ------ |
| `osd`    | arm and disarm (words on screen and the flight timer counting), junk    | done   |
| `motion` | motion curve for the timeline; takeoff = 2 s of motion while armed      | done   |
| `trim`   | takeoff - 1 s to final disarm + 1.5 s                                   | done   |
| `crash`  | disarm + re-arm after takeoff                                            | done   |
| `crash`  | crashes without a disarm (bounce and keep going)                         | todo   |

### Arm and disarm

Two signals, so either works if an OSD lacks the other:

- **Words:** "ARMED" on arming; "DISARMED" or the post-flight stats screen on disarming.
- **Flight timer:** whichever `MM:SS` on screen counts up one second per second,
  wherever it is. It only counts while armed. If two elements count (a
  time-since-power-on too), the one that counts for less time wins.

If no text can be read at all, the clip is trimmed by motion alone and marked
"motion only". The OSD has to be burned into the recording to be read.

So far tested on HDZero goggle DVR (digital, and analog received through the
goggles), both with a Betaflight OSD.

The `events.json` format is defined in `analyzer/whoopdvr/events.py` and mirrored
in `web/src/lib/types.ts`.
