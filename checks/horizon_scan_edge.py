#!/usr/bin/env python3
"""Option 2, step 1c: straight horizontal hair edges. Per frame (480x270 gray), hair = value < 200.
A 'horizon' is a run of >= MINLEN px along one row where hair stops dead (hair above, white
below, or the reverse), away from the frame border. -> mirror/horizon_edge.csv"""
import csv, subprocess, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import FFMPEG
W, H, MINLEN = 480, 270, 60
p = subprocess.Popen([FFMPEG, "-v", "error", "-i", str(ROOT / "film/her_cut/Pocahontas_her_cut.mp4"),
                      "-vf", f"scale={W}:{H}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                     stdout=subprocess.PIPE, bufsize=W * H * 64)
w = csv.writer(open(ROOT / "mirror/horizon_edge.csv", "w", newline=""))
w.writerow(["cut_frame", "row", "run", "side"])


def longest(b):
    best = cur = 0
    for v in b:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


i = 0
while True:
    b = p.stdout.read(W * H)
    if len(b) < W * H: break
    h = np.frombuffer(b, np.uint8).reshape(H, W) < 200
    # bottom edge of hair: hair at y (and y-1), white at y+2 (2 px to allow the soft edge)
    bot = h[2:H - 4] & h[1:H - 5] & ~h[4:H - 2] & ~h[5:H - 1]
    top = ~h[2:H - 4] & ~h[1:H - 5] & h[4:H - 2] & h[5:H - 1]
    for side, e in (("bottom", bot), ("top", top)):
        rows = np.where(e.sum(1) >= MINLEN)[0]
        if len(rows):
            L = [longest(e[r]) for r in rows]
            j = int(np.argmax(L))
            if L[j] >= MINLEN:
                w.writerow([i, int(rows[j]) + 3, L[j], side])
    i += 1
print("frames", i)
