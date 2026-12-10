#!/usr/bin/env python3
"""Contact sheet of horizon-scan candidates (one frame per run, run length >= MINRUN)."""
import csv, subprocess, sys
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import FFMPEG
MINRUN = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OUTP = sys.argv[2] if len(sys.argv) > 2 else "mirror/img/01_horizon_candidates.jpg"
FPS = 24000 / 1001
rows = [r for r in csv.DictReader(open(ROOT / "mirror/horizon_scan.csv")) if int(r["band_rows"]) <= 12]
runs = []
for r in rows:
    f = int(r["cut_frame"])
    if runs and f <= runs[-1][-1][0] + 3: runs[-1].append((f, float(r["row_cov"])))
    else: runs.append([(f, float(r["row_cov"]))])
picks = [max(r, key=lambda x: x[1])[0] for r in runs if r[-1][0] - r[0][0] + 1 >= MINRUN]
print(len(picks), "runs")
tiles = []
for f in picks:
    b = subprocess.run([FFMPEG, "-v", "error", "-ss", f"{f / FPS:.4f}", "-i", str(ROOT / "film/her_cut/Pocahontas_her_cut.mp4"),
                        "-frames:v", "1", "-vf", "scale=384:216", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    t = np.frombuffer(b[:384 * 216 * 3], np.uint8).reshape(216, 384, 3).copy()
    cv2.rectangle(t, (0, 0), (383, 215), (180, 180, 180), 1)
    cv2.putText(t, f"cut f{f}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    tiles.append(t)
while len(tiles) % 6: tiles.append(np.full((216, 384, 3), 90, np.uint8))
g = np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)])
Path(ROOT / OUTP).parent.mkdir(parents=True, exist_ok=True)
cv2.imwrite(str(ROOT / OUTP), g, [cv2.IMWRITE_JPEG_QUALITY, 85])
