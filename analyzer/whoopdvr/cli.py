"""whoopdvr command line.

    whoopdvr days                 list flying days in raw-dvr/
    whoopdvr ingest <day>         480p proxy + starter events.json for every clip
    whoopdvr analyze <day>        scan every clip once (cached), then run the detectors
    whoopdvr run <day>            ingest + analyze
"""

from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .detectors import PIPELINE
from .events import ClipEvents
from .ingest import ingest_day
from .paths import DATA_DIR, RAW_DIR
from .scan import load_scan, scan_clip


def cmd_days(_: argparse.Namespace) -> None:
    for d in sorted(p for p in RAW_DIR.iterdir() if p.is_dir()):
        n = sum(1 for _ in d.glob("*.ts"))
        print(f"{d.name}\t{n} .ts files")


def cmd_ingest(a: argparse.Namespace) -> None:
    ingest_day(a.day, force=a.force)


def _read(folder: Path, force: bool) -> str:
    """The slow step, cached: motion (scan.npz) and on-screen text (ocr.json)."""
    if not force and (folder / "scan.npz").exists() and (folder / "ocr.json").exists():
        return f"cached  {folder.name}"
    t0 = time.time()
    scan_clip(folder / "proxy.mp4", folder)
    return f"read    {folder.name} in {time.time() - t0:.0f}s"


def cmd_analyze(a: argparse.Namespace) -> None:
    folders = sorted(p for p in (DATA_DIR / a.day).iterdir() if (p / "events.json").exists())
    # One clip per core; longest first, so one doesn't run on alone at the end.
    by_size = sorted(folders, key=lambda f: -(f / "proxy.mp4").stat().st_size)
    workers = max(1, (os.cpu_count() or 2) - 2)
    t0 = time.time()
    with ProcessPoolExecutor(workers) as pool:
        for msg in pool.map(_read, by_size, [a.rescan] * len(by_size)):
            print(msg, flush=True)
    print(f"reading took {time.time() - t0:.0f}s")

    only = set(a.only.split(",")) if a.only else None
    for folder in folders:
        clip = ClipEvents.load(folder / "events.json")
        feats = load_scan(folder / "scan.npz")
        for name, run in PIPELINE:
            if only and name not in only:
                continue
            run(clip, feats, folder)
            if name not in clip.analyzed:
                clip.analyzed.append(name)
        clip.events.sort(key=lambda e: e.t)
        clip.save(folder / "events.json")
        if clip.junk:
            print(f"{clip.clip}  JUNK ({clip.junk_reason})")
        else:
            kinds = [e.kind for e in clip.events]
            counts = ", ".join(f"{kinds.count(k)} {k}" for k in dict.fromkeys(kinds))
            trim = f"{clip.trim_in}-{clip.trim_out}s" if clip.trim_in is not None else "no trim"
            how = "" if clip.osd_read else "  (no readable OSD: motion only)"
            print(f"{clip.clip}  trim {trim} of {clip.duration:.0f}s  [{counts}]{how}")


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
        s.add_argument("--rescan", action="store_true", help="read the video again (motion and text)")
        s.add_argument("--only", help="comma list of detectors, e.g. osd,motion")
        s.set_defaults(fn=fn)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
