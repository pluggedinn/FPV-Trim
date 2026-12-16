"""whoopdvr command line.

    whoopdvr days                 list race days in raw-dvr/
    whoopdvr ingest <day>         480p proxy + starter events.json for every clip
    whoopdvr analyze <day>        scan every clip once (cached), then run the detectors
    whoopdvr run <day>            ingest + analyze
    whoopdvr gate <day> <clip> <t>   time laps at the gate seen at <t> seconds of <clip>
    whoopdvr gate <day> --clear      go back to the automatically picked spot
"""

from __future__ import annotations

import argparse
import json
import sys
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .detectors import AFTER_TRACK, PER_CLIP
from .events import ClipEvents
from .ingest import ingest_day
from .paths import DATA_DIR, RAW_DIR, ROOT
from .scan import load_scan, scan_clip
from .passes import write_pass_frames
from .detectors.gates import passes
from .scan import SCAN_FPS
from .track import descriptors, flight_window
from .track import build_track, check_pick, clear_pick, load_track, pick_window, save_pick, save_track


def cmd_days(_: argparse.Namespace) -> None:
    for d in sorted(p for p in RAW_DIR.iterdir() if p.is_dir()):
        n = sum(1 for _ in d.glob("*.ts"))
        print(f"{d.name}\t{n} .ts files")


def cmd_ingest(a: argparse.Namespace) -> None:
    ingest_day(a.day, force=a.force)


def _scan(folder: Path, force: bool) -> str:
    out = folder / "scan.npz"
    if force or not out.exists():
        clip = ClipEvents.load(folder / "events.json")
        t0 = time.time()
        scan_clip(ROOT / clip.raw, out)
        return f"scanned {folder.name} in {time.time() - t0:.0f}s"
    return f"cached  {folder.name}"


def run_detectors(clip: ClipEvents, feats, folder: Path, steps, only: set[str] | None) -> None:
    for name, run in steps:
        if only and name not in only:
            continue
        run(clip, feats, folder)
        if name not in clip.analyzed:
            clip.analyzed.append(name)
    clip.events.sort(key=lambda e: e.t)


def cmd_analyze(a: argparse.Namespace) -> None:
    folders = sorted(p for p in (DATA_DIR / a.day).iterdir() if (p / "events.json").exists())
    # Decoding is the slow part; a few clips at once keeps the cores busy.
    workers = max(1, min(4, (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(workers) as pool:
        for msg in pool.map(_scan, folders, [a.rescan] * len(folders)):
            print(msg)

    only = set(a.only.split(",")) if a.only else None
    loaded = []
    for folder in folders:
        clip = ClipEvents.load(folder / "events.json")
        feats = load_scan(folder / "scan.npz")
        run_detectors(clip, feats, folder, PER_CLIP, only)
        loaded.append((folder, clip, feats))

    # The track model comes from the whole day, so it's built between the two phases.
    day_dir = DATA_DIR / a.day
    if a.retrack or load_track(day_dir) is None:
        built = build_track(a.day, [(c, f) for _, c, f in loaded])
        if built:
            save_track(day_dir, *built)
            t = built[0]
            print(f"track: lap ~{t.period:.1f}s, anchors " + ", ".join(
                f"{x.label} @ {x.clip} {x.t:.1f}s ({x.repeats} passes)" for x in t.anchors))

    relap(day_dir, loaded, only)


def relap(day_dir: Path, loaded, only: set[str] | None = None, quiet: bool = False) -> list[dict]:
    """Run the track-based detectors on every clip, save, and write pass frames."""
    summary = []
    for folder, c, feats in loaded:
        run_detectors(c, feats, folder, AFTER_TRACK, only)
        c.save(folder / "events.json")
        clean = [l.duration for l in c.laps if not l.crash and not l.estimated]
        if not c.junk:
            summary.append({"clip": c.clip, "passes": sum(e.kind == "gate" for e in c.events),
                            "laps": len(c.laps), "best": round(min(clean), 2) if clean else None})
        if quiet:
            continue
        if c.junk:
            print(f"{c.clip}  JUNK ({c.junk_reason})")
        else:
            kinds = [e.kind for e in c.events]
            counts = ", ".join(f"{kinds.count(k)} {k}" for k in dict.fromkeys(kinds))
            trim = f"{c.trim_in}-{c.trim_out}s" if c.trim_in is not None else "no trim"
            clean = [l.duration for l in c.laps if not l.crash and not l.estimated]
            best = f"  best {min(clean):.2f}s" if clean else ""
            print(f"{c.clip}  trim {trim} of {c.duration:.0f}s  [{counts}]  {len(c.laps)} laps{best}")
    loaded_track = load_track(day_dir)
    if loaded_track:
        write_pass_frames(day_dir, [c for _, c, _ in loaded], loaded_track[0])
    return summary


def _load_day(day: str):
    folders = sorted(p for p in (DATA_DIR / day).iterdir() if (p / "scan.npz").exists())
    return [(f, ClipEvents.load(f / "events.json"), load_scan(f / "scan.npz")) for f in folders]


def day_match(loaded, window, track) -> float:
    """Median match score of an anchor's passes over the whole day."""
    scores = []
    for _, c, feats in loaded:
        win = flight_window(c)
        if win is None:
            continue
        found = passes(descriptors(feats["thumb"]), window, int(win[0] * SCAN_FPS),
                       int(win[1] * SCAN_FPS), int(track.min_gap * SCAN_FPS))
        scores += [s for _, s in found if s < 0.99]  # not the picked frame itself
    return float(np.median(scores)) if scores else 0.0


def cmd_gate(a: argparse.Namespace) -> None:
    """Pick the start/finish gate. With --json, prints one JSON object for the web app."""
    day_dir = DATA_DIR / a.day

    def done(result: dict) -> None:
        if a.json:
            print(json.dumps(result))
        else:
            for w in result.get("warnings", []):
                print("warning:", w)
            for c in result.get("clips", []):
                best = f"best {c['best']:.2f}s" if c["best"] else "no clean lap"
                print(f"{c['clip']}  {c['passes']} passes, {c['laps']} laps, {best}")
            if result.get("warnings") and not result["ok"]:
                print("not saved; add --force to use it anyway")
        sys.exit(0 if result["ok"] else 1)

    loaded_track = load_track(day_dir)
    if loaded_track is None:
        done({"ok": False, "warnings": [f"Run 'whoopdvr analyze {a.day}' first."]})
    loaded = _load_day(a.day)
    if a.clear:
        clear_pick(day_dir)
        done({"ok": True, "warnings": [], "clips": relap(day_dir, loaded, quiet=True)})
    if a.clip is None or a.t is None:
        done({"ok": False, "warnings": ["Give a clip and a time, or --clear."]})

    match = [(f, c, x) for f, c, x in loaded if c.clip == a.clip]
    if not match:
        done({"ok": False, "warnings": [f"No scanned clip called {a.clip}."]})
    _, clip, feats = match[0]
    window = pick_window(feats, a.t)
    if window is None:
        done({"ok": False, "warnings": ["That time is outside the clip."]})
    track, windows = loaded_track
    repeats, warnings = check_pick(clip, feats, a.t, track.period)
    auto = [w for w, x in zip(windows, track.anchors) if not x.picked]
    if not warnings and auto:
        mine, theirs = day_match(loaded, window, track), day_match(loaded, auto[0], track)
        if mine < theirs - 0.1:
            warnings.append(
                f"This view matches loosely across the day (typical match {mine:.2f}, vs {theirs:.2f} "
                "for the automatic spot), so lap times could be off by a few tenths. A frame where "
                "the gate is close, large and centred usually matches better.")
    if warnings and not a.force:
        done({"ok": False, "warnings": warnings})
    save_pick(day_dir, a.clip, a.t, window, repeats)
    done({"ok": True, "warnings": warnings, "clips": relap(day_dir, loaded, quiet=True)})


def cmd_run(a: argparse.Namespace) -> None:
    cmd_ingest(a)
    cmd_analyze(a)


def main() -> None:
    p = argparse.ArgumentParser(prog="whoopdvr")
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("days")
    s.set_defaults(fn=cmd_days)

    for name, fn in (("ingest", cmd_ingest), ("analyze", cmd_analyze), ("run", cmd_run)):
        s = sub.add_parser(name)
        s.add_argument("day")
        s.add_argument("--force", action="store_true", help="redo proxies and events.json")
        s.add_argument("--rescan", action="store_true", help="decode the video again")
        s.add_argument("--only", help="comma list of detectors, e.g. osd,motion")
        s.add_argument("--retrack", action="store_true", help="pick the lap anchors again")
        s.set_defaults(fn=fn)

    s = sub.add_parser("gate", help="pick the start/finish gate")
    s.add_argument("day")
    s.add_argument("clip", nargs="?")
    s.add_argument("t", nargs="?", type=float, help="seconds into the clip")
    s.add_argument("--clear", action="store_true", help="forget the picked gate")
    s.add_argument("--force", action="store_true", help="save even if the pick looks wrong")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_gate)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
