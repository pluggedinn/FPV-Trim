"""Where things live.

A footage folder is any folder with videos directly in it (one flying day).
Everything the analyzer makes goes inside it, so results travel with the
footage, which itself is never modified:

    <folder>/<clip>.ts|mp4|mov
    <folder>/whoopdvr-results/<clip>/proxy.mp4     small 480p copy for the browser
    <folder>/whoopdvr-results/<clip>/scan.npz      how much the picture moves
    <folder>/whoopdvr-results/<clip>/ocr.json      text read off the screen
    <folder>/whoopdvr-results/<clip>/motion.json   motion curve for the timeline
    <folder>/whoopdvr-results/<clip>/events.json   everything found (see events.py)

The repo keeps only a list of the folders you have opened (data/library.json),
shared by the CLI and the web app.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIBRARY = ROOT / "data" / "library.json"

RESULTS = "whoopdvr-results"
VIDEO_EXTS = (".ts", ".mp4", ".mov")  # first one wins if a clip is there twice
