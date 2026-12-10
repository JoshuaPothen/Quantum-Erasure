#!/usr/bin/env python3
"""Option 2: source | saved-mask composite pairs for chosen frames of one segment.
Usage: python checks/seg_inspect.py SEG f1,f2,... OUT.jpg   (f = 1-based frame in the segment)"""
import csv, json, sys
from pathlib import Path
import cv2, numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import iter_frames, FPS
VIDEO = str(ROOT / "Pocahontas (1995) BDrip 1080p ENG-ITA MultiSub x264 blyuray -Shiv@.mkv")
seg, fs, out = int(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], sys.argv[3]
d = ROOT / f"film/segments/seg{seg:04d}"
pf = json.load(open(d / "qc.json"))["per_frame"]
film = {x["f"]: x["film"] for x in pf}
want = {film[f]: f for f in fs}
s, e = min(want), max(want)
tiles = []
got = {}
for idx, fr in iter_frames(VIDEO, start_s=(s - 2) / FPS, end_s=(e + 2) / FPS):
    if idx in want:
        got[want[idx]] = fr
for f in fs:
    fr = got[f]
    m = cv2.imread(str(d / "masks" / f"f_{f:04d}.png"), cv2.IMREAD_GRAYSCALE)
    al = (m.astype(np.float32) / 255)[..., None]
    comp = (fr * al + 255 * (1 - al)).astype(np.uint8)
    o = fr.copy()
    cs, _ = cv2.findContours((m > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(o, cs, -1, (0, 0, 255), 4)
    row = np.hstack([cv2.resize(o, (640, 360), interpolation=cv2.INTER_AREA),
                     cv2.resize(comp, (640, 360), interpolation=cv2.INTER_AREA)])
    cv2.putText(row, f"seg {seg} f{f}", (8, 30), 0, 0.9, (0, 255, 255), 2)
    tiles.append(row)
Path(out).parent.mkdir(parents=True, exist_ok=True)
cv2.imwrite(out, np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 85])
