#!/usr/bin/env python3
"""Option 2, step 1b: faint lines. Per frame (480x270 gray), rows where 'not quite white' pixels
(value < 246, ignoring solid hair < 120 and its 3-px surround) cover > 25% of the width.
-> mirror/horizon_faint.csv"""
import csv, subprocess, sys
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import FFMPEG
W, H = 480, 270
p = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(ROOT / "film/her_cut/Pocahontas_her_cut.mp4"),
                      "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                     stdout=subprocess.PIPE, bufsize=W * H * 64)
w = csv.writer(open(ROOT / "mirror/horizon_faint.csv", "w", newline=""))
w.writerow(["cut_frame", "row", "row_cov", "band_rows"])
i = 0; k = np.ones((7, 7), np.uint8)
while True:
    b = p.stdout.read(W * H)
    if len(b) < W * H: break
    g = np.frombuffer(b, np.uint8).reshape(H, W)
    hair = cv2.dilate((g < 200).astype(np.uint8), k) > 0
    faint = (g < 246) & ~hair
    cov = faint.mean(1)
    r = int(cov.argmax())
    if cov[r] > 0.25:
        w.writerow([i, r, round(float(cov[r]), 3), int((cov > 0.25).sum())])
    i += 1
print("frames", i)
