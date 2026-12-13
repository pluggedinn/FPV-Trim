"""whoopdvr command line.

    whoopdvr days                 list race days in raw-dvr/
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
from .paths import DATA_DIR, RAW_DIR, ROOT
from .scan import load_scan, scan_clip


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


def analyze_folder(folder: Path, only: set[str] | None) -> ClipEvents:
    path = folder / "events.json"
    clip = ClipEvents.load(path)
    feats = load_scan(folder / "scan.npz")
    for name, run in PIPELINE:
        if only and name not in only:
            continue
        run(clip, feats, folder)
        if name not in clip.analyzed:
            clip.analyzed.append(name)
    clip.events.sort(key=lambda e: e.t)
    clip.save(path)
    return clip


def cmd_analyze(a: argparse.Namespace) -> None:
    folders = sorted(p for p in (DATA_DIR / a.day).iterdir() if (p / "events.json").exists())
    # Decoding is the slow part; a few clips at once keeps the cores busy.
    workers = max(1, min(4, (os.cpu_count() or 2) // 2))
    with ProcessPoolExecutor(workers) as pool:
        for msg in pool.map(_scan, folders, [a.rescan] * len(folders)):
            print(msg)

    only = set(a.only.split(",")) if a.only else None
    for folder in folders:
        c = analyze_folder(folder, only)
        if c.junk:
            print(f"{c.clip}  JUNK ({c.junk_reason})")
        else:
            kinds = [e.kind for e in c.events]
            summary = ", ".join(f"{kinds.count(k)} {k}" for k in dict.fromkeys(kinds))
            trim = f"{c.trim_in}-{c.trim_out}s" if c.trim_in is not None else "no trim"
            print(f"{c.clip}  trim {trim} of {c.duration:.0f}s  [{summary}]")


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
        s.set_defaults(fn=fn)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
