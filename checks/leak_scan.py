#!/usr/bin/env python3
"""Option 2, step 1d: background leaks in the her cut (the 'horizon line').
Her hair is near-black (in night/tinted scenes dark blue/purple). Water, sky and land that
leaked into the mask are lighter. Per frame at 480x270: shown = value < 235;
light = shown & value > LIGHT. Writes mirror/leak_scan.csv with cut frame, segment,
shown share, light share of the frame, and the widest light row.
Usage: python checks/leak_scan.py [VIDEO] [OUT.csv]   (default: the v1.0 her cut -> mirror/leak_scan.csv)"""
import csv, subprocess, sys
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import FFMPEG
W, H, LIGHT = 480, 270, 90
idx = list(csv.DictReader(open(ROOT / "film/her_cut/index.csv")))
seg_of = []
for r in idx:
    seg_of += [int(r["seg"])] * int(r["frames"])
SRC = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "film/her_cut/Pocahontas_her_cut.mp4")
DST = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / "mirror/leak_scan.csv")
p = subprocess.Popen([FFMPEG, "-v", "error", "-i", SRC,
                      "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                     stdout=subprocess.PIPE, bufsize=W * H * 3 * 32)
w = csv.writer(open(DST, "w", newline=""))
w.writerow(["cut_frame", "seg", "shown", "light", "light_row_cov"])
i = 0
er = np.ones((5, 5), np.uint8)
while True:
    b = p.stdout.read(W * H * 3)
    if len(b) < W * H * 3: break
    a = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    v = a.max(2)
    shown = v < 235
    # erode so the soft white-blended rim of dark hair doesn't count as light
    core = cv2.erode(shown.astype(np.uint8), er) > 0
    light = core & (v > LIGHT)
    w.writerow([i, seg_of[i], round(float(shown.mean()), 4), round(float(light.mean()), 4),
                round(float(light.mean(1).max()), 3)])
    i += 1
print("frames", i)
