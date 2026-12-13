"""whoopdvr command line.

    whoopdvr days                 list race days in raw-dvr/
    whoopdvr ingest <day>         remux + proxy + starter events.json for every clip
    whoopdvr analyze <day>        run the detectors on every ingested clip
"""

from __future__ import annotations

import argparse

from .detectors import PIPELINE
from .events import ClipEvents
from .ingest import ingest_day
from .paths import DATA_DIR, RAW_DIR


def cmd_days(_: argparse.Namespace) -> None:
    for d in sorted(p for p in RAW_DIR.iterdir() if p.is_dir()):
        n = sum(1 for _ in d.glob("*.ts"))
        print(f"{d.name}\t{n} .ts files")


def cmd_ingest(a: argparse.Namespace) -> None:
    ingest_day(a.day, force=a.force)


def cmd_analyze(a: argparse.Namespace) -> None:
    only = set(a.only.split(",")) if a.only else None
    for folder in sorted(p for p in (DATA_DIR / a.day).iterdir() if p.is_dir()):
        path = folder / "events.json"
        clip = ClipEvents.load(path)
        for name, run in PIPELINE:
            if only and name not in only:
                continue
            run(clip, folder)
            if name not in clip.analyzed:
                clip.analyzed.append(name)
        clip.save(path)
        print(f"analyzed {folder.name}")


def main() -> None:
    p = argparse.ArgumentParser(prog="whoopdvr")
    sub = p.add_subparsers(required=True)

    s = sub.add_parser("days")
    s.set_defaults(fn=cmd_days)

    s = sub.add_parser("ingest")
    s.add_argument("day")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_ingest)

    s = sub.add_parser("analyze")
    s.add_argument("day")
    s.add_argument("--only", help="comma list of detectors, e.g. osd,motion")
    s.set_defaults(fn=cmd_analyze)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
