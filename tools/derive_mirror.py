#!/usr/bin/env python3
"""
Option 2 (mirror/README.md, step 5): build the `multiply` and `blend` mirrored cuts from the
saved frames of the cleaned plain render, instead of re-reading the source.

Both modes depend only on the white composite C (tools/render_her_cut.render):
  multiply = C * CF / 255,   blend = (C + CF) / 2,   CF = C flipped upside down
so they are exactly what render_her_cut.py would produce from the same frames. (`over` also needs the
hair alpha, so it's rendered from source.) Four processes rendering in parallel ran at about 1 fps
each; this runs at disk/encode speed.

Usage: python tools/derive_mirror.py [--modes multiply,blend] [--workers 6]
  in:  mirror/out/frames_plain/cNNNNNN.png  (from render_her_cut.py --mode plain --frames ...)
  out: mirror/out/Pocahontas_her_cut_mirror_<mode>.mp4 + .json, frames in mirror/out/frames_<mode>/
"""
import argparse
import json
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import FFMPEG  # noqa: E402

OUT = ROOT / "mirror" / "out"
SRC = OUT / "frames_plain"
MODES = []


def work(i):
    c = cv2.imread(str(SRC / f"c{i:06d}.png")).astype(np.float32)
    cf = c[::-1]
    res = {}
    for m in MODES:
        o = c * cf / 255 if m == "multiply" else (c + cf) / 2
        o = np.clip(o + 0.5, 0, 255).astype(np.uint8)
        cv2.imwrite(str(OUT / f"frames_{m}" / f"c{i:06d}.png"), o, [cv2.IMWRITE_PNG_COMPRESSION, 3])
        res[m] = o.tobytes()
    return res


def init(modes):
    MODES[:] = modes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", default="multiply,blend")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    modes = a.modes.split(",")
    meta = json.load(open(OUT / "Pocahontas_her_cut_v1.1_clean.json"))
    n = meta["frames"]
    pipes = {}
    for m in modes:
        (OUT / f"frames_{m}").mkdir(exist_ok=True)
        pipes[m] = subprocess.Popen([FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                     "-s", "1920x1080", "-framerate", "24000/1001", "-i", "-",
                                     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                                     "-g", "48", "-movflags", "+faststart",
                                     str(OUT / f"Pocahontas_her_cut_mirror_{m}.mp4")], stdin=subprocess.PIPE)
    t0 = time.time()
    with Pool(a.workers, initializer=init, initargs=(modes,)) as pool:
        for i, res in enumerate(pool.imap(work, range(n), chunksize=8)):
            for m in modes:
                pipes[m].stdin.write(res[m])
            if i % 2000 == 0:
                el = time.time() - t0
                print(f"{i}/{n}  {i / max(el, 1e-6):.1f} fps  {el / 60:.1f} min", flush=True)
    for m in modes:
        pipes[m].stdin.close()
        if pipes[m].wait():
            sys.exit(f"ffmpeg failed for {m}")
        json.dump({"mode": m, "frames": n, "derived_from": "frames_plain", "segments": meta["segments"],
                   "seconds": round(time.time() - t0)},
                  open(OUT / f"Pocahontas_her_cut_mirror_{m}.json", "w"), indent=1)
    print("done", n, "frames", round((time.time() - t0) / 60, 1), "min")


if __name__ == "__main__":
    main()
