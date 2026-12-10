#!/usr/bin/env python3
"""
Option 2, step 1: find "horizon lines" in the her cut (mirror/README.md).

Decodes film/her_cut/Pocahontas_her_cut.mp4 at 480x270 gray and, per frame, finds rows
where non-white pixels run across a wide share of the width but the band is thin
(a line, not a head of hair). Writes mirror/horizon_scan.csv: cut frame, widest row
coverage, band thickness, row.
"""
import csv, subprocess, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import FFMPEG
W, H = 480, 270
src = ROOT / "film/her_cut/Pocahontas_her_cut.mp4"
p = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(src), "-vf", f"scale={W}:{H}:flags=area",
                      "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, bufsize=W * H * 64)
out = open(ROOT / "mirror/horizon_scan.csv", "w", newline="")
w = csv.writer(out); w.writerow(["cut_frame", "row", "row_cov", "band_rows", "nonwhite"])
i = 0
while True:
    b = p.stdout.read(W * H)
    if len(b) < W * H: break
    g = np.frombuffer(b, np.uint8).reshape(H, W)
    nw = g < 235
    cov = nw.mean(1)
    r = int(cov.argmax())
    if cov[r] > 0.35:
        band = int((cov > 0.35).sum())
        w.writerow([i, r, round(float(cov[r]), 3), band, round(float(nw.mean()), 4)])
    i += 1
print("frames", i)
