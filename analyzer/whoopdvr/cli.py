"""whoopdvr command line.

    whoopdvr run <folder>     analyze every video in a folder

Results go in <folder>/whoopdvr-results/, and the folder shows up in the web
app. Running it again only does what's new; --rescan reads the videos again.
With --json it prints one progress message per line (the web app uses this).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import queue
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .ingest import videos
from .library import register
from .paths import RESULTS
from .pipeline import process_clip


def _work(video: str, folder: str, messages, force: bool, rescan: bool, only) -> None:
    v, f = Path(video), Path(folder)
    try:
        process_clip(v, f / RESULTS / v.stem, f.name, messages.put, force, rescan, only)
    except Exception as e:  # one broken file shouldn't stop the rest
        messages.put({"type": "clip", "clip": v.stem, "stage": "error", "error": str(e)})


def _say(m: dict) -> None:
    """The plain-text version of a progress message."""
    if m["type"] != "clip":
        return
    if m["stage"] == "error":
        print(f"{m['clip']}  FAILED: {m['error']}", flush=True)
    elif m["stage"] == "done":
        if m["junk"]:
            print(f"{m['clip']}  junk ({m['junk_reason']})", flush=True)
            return
        kinds = [e["kind"] for e in m["events"]]
        counts = ", ".join(f"{kinds.count(k)} {k}" for k in dict.fromkeys(kinds))
        trim = f"{m['trim_in']}-{m['trim_out']}s" if m["trim_in"] is not None else "no trim"
        print(f"{m['clip']}  trim {trim} of {m['duration']:.0f}s  [{counts}]", flush=True)


def cmd_run(a: argparse.Namespace) -> None:
    emit = (lambda m: print(json.dumps(m), flush=True)) if a.json else _say

    def fail(why: str) -> None:
        if a.json:
            emit({"type": "failed", "error": why})
        else:
            print(why, file=sys.stderr)
        sys.exit(1)

    folder = Path(a.folder).expanduser().resolve()
    if not folder.is_dir():
        fail(f"Not a folder: {folder}")
    missing = [tool for tool in ("ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing:
        fail(f"Install ffmpeg first ({' and '.join(missing)} not found).")
    found = videos(folder)
    if not found:
        fail(f"No .ts, .mp4 or .mov files directly in {folder}")
    try:
        (folder / RESULTS).mkdir(exist_ok=True)
    except OSError as e:
        fail(f"Can't write results into {folder}: {e}")
    register(folder)

    only = set(a.only.split(",")) if a.only else None
    emit({"type": "start", "clips": [v.stem for v in found]})
    t0 = time.time()
    # One clip per core; longest first, so one doesn't run on alone at the end.
    by_size = sorted(found, key=lambda v: -v.stat().st_size)
    workers = max(1, min(len(found), (os.cpu_count() or 2) - 2, 61))  # 61: Windows' limit
    with multiprocessing.Manager() as manager, ProcessPoolExecutor(workers) as pool:
        messages = manager.Queue()
        jobs = [pool.submit(_work, str(v), str(folder), messages, a.force, a.rescan, only) for v in by_size]
        while True:
            try:
                emit(messages.get(timeout=0.2))
            except queue.Empty:
                if all(j.done() for j in jobs):
                    break
        for job in jobs:
            job.result()
    took = round(time.time() - t0)
    emit({"type": "finished", "seconds": took})
    if not a.json:
        print(f"done in {took}s")


def main() -> None:
    p = argparse.ArgumentParser(prog="whoopdvr")
    sub = p.add_subparsers(required=True)
    s = sub.add_parser("run", help="analyze every video in a folder")
    s.add_argument("folder")
    s.add_argument("--force", action="store_true", help="start over: redo previews and results")
    s.add_argument("--rescan", action="store_true", help="read the videos again (motion and text)")
    s.add_argument("--only", help="comma list of detectors, e.g. osd,motion")
    s.add_argument("--json", action="store_true", help="print progress as JSON lines")
    s.set_defaults(fn=cmd_run)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
