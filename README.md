# fpv-trim

Go through a day's worth of FPV DVR without watching all of
it. The analyzer finds the dead time before takeoff and after landing, and marks
arm, takeoff, crashes and disarm on a timeline.

![Choosing a folder, watching the analysis find arm, takeoff, crashes and disarm, then sorting the flights](docs/analyze.gif)

![Opening a flight at takeoff, jumping to a crash, and the export button](docs/review.gif)

## Get started

You need [Node](https://nodejs.org) 20.9+, [Python](https://www.python.org) 3.10+
and ffmpeg (`brew install ffmpeg`, `sudo apt install ffmpeg` or
`winget install ffmpeg`).

```bash
git clone https://github.com/pluggedinn/FPV-Trim.git fpv-trim
cd fpv-trim
npm run setup
npm run dev          # then open http://localhost:3000
```

In the app, **Choose folder…** opens your computer's folder window. Pick a folder
with a day of recordings directly in it (`.ts`, `.mp4` or `.mov`) and the analysis
starts. You can watch each
clip being read, cancel, and open finished clips while the rest are running.

`npm start` runs the faster production build instead of the development server.

Developed on macOS. Linux and Windows should work but haven't been tried.

## Command line

The same analysis without the browser. The folder then shows up in the app.

```bash
analyzer/.venv/bin/fpvtrim run /path/to/folder      # Windows: analyzer\.venv\Scripts\fpvtrim
```

Running it again only reads new videos (the detectors always re-run, which takes
a second). `--rescan` reads every video again, `--force` also remakes the preview
copies, `--only osd,motion` runs some detectors.

## Where things go

```
<your folder>/*.ts|mp4|mov               your recordings, never changed
<your folder>/fpvtrim-results/<clip>/   proxy.mp4 (480p copy), events.json and caches
data/library.json                        in the repo: which folders you have opened
```

Results take about a tenth of the space of the recordings. Delete
`fpvtrim-results/` to start over.

The server only listens on your own computer (127.0.0.1), because the app can
read your footage and run programs.

On a clip's page, **Export trimmed clip** downloads just the trimmed part as an
`.mp4` in the original quality (copied, not re-encoded).

The code is in `analyzer/` (Python: reading and detectors) and `web/` (Next.js:
folder picker, progress, clip player, timeline).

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

The `events.json` format is defined in `analyzer/fpvtrim/events.py` and mirrored
in `web/src/lib/types.ts`.

## License

[MIT](LICENSE)
