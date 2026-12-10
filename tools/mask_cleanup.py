#!/usr/bin/env python3
"""
Option 2 (mirror/README.md, step 2): remove background leaks -- the "horizon line" -- from saved
segment masks, without rerunning SAM3.

The leaks sit INSIDE instances the identity classifier correctly scored as hers (one SAM3
instance covering hair + water, or hair + Meeko), so a track `drop` in film/overrides.json
can't remove them. Instead film/cleanup.json lists per-segment rules applied to
film/segments/segNNNN/masks/f_NNNN.png at render time:

  {"682": [{"frames": [38, 56], "op": "blank", "why": "..."}, ...]}

ops (frames = inclusive 1-based range within the segment):
  blank                    mask -> 0 (the whole frame is a leak)
  dark   max_v             keep only mask pixels whose source value max(B,G,R) <= max_v
                           (her hair is near-black; Meeko, the helmet, foliage are lighter),
                           then close small gaps and fill enclosed holes (blue highlight lines in the hair);
                           optional open: px opening that drops thin ink outlines
  bright min_v             the reverse, for tinted scenes where her hair is lit and the leak
                           is a near-black silhouette (seg 1161: the cliff)
  components  min_share    keep connected components >= min_share x the largest one
  box    xywh              erase a rectangle (full-res pixel coords)

Masks on disk are never changed; clean() returns a new uint8 alpha.

Preview: python tools/mask_cleanup.py SEG f1,f2,... OUT.jpg
  -> rows of [source+outline | before | after]
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RULES_JSON = ROOT / "film" / "cleanup.json"


def load_rules():
    if not RULES_JSON.exists():
        return {}
    return {int(k): v for k, v in json.load(open(RULES_JSON)).items() if not k.startswith("_")}


def _soft(hard, orig):
    """Hard bool mask -> soft alpha, never brighter than the original soft alpha."""
    g = cv2.GaussianBlur(hard.astype(np.uint8) * 255, (5, 5), 2)
    return np.minimum(g, orig)


def clean(rules, f, mask, frame):
    """rules: this segment's list; f: 1-based frame; mask: uint8 alpha; frame: BGR source."""
    out = mask
    for r in rules:
        a, b = r["frames"]
        if not a <= f <= b:
            continue
        op = r["op"]
        if op == "blank":
            out = np.zeros_like(out)
        elif op == "dark":
            v = frame.max(2)
            hard = (out > 127) & (v <= r["max_v"])
            k = r.get("close", 9)
            hard = cv2.morphologyEx(hard.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((k, k), np.uint8)) > 0
            hard = _fill_holes(hard) & (out > 127)   # highlight lines inside the hair come back
            if r.get("open"):
                o = r["open"]
                hard = cv2.morphologyEx(hard.astype(np.uint8), cv2.MORPH_OPEN, np.ones((o, o), np.uint8)) > 0
            out = _soft(_drop_small(hard, r.get("min_px", 400)), out)
        elif op == "bright":
            hard = (out > 127) & (frame.max(2) >= r["min_v"])
            hard = cv2.morphologyEx(hard.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) > 0
            out = _soft(_drop_small(hard, r.get("min_px", 400)), out)
        elif op == "components":
            hard = out > 127
            n, lab, st, _ = cv2.connectedComponentsWithStats(hard.astype(np.uint8), 8)
            if n > 2:
                areas = st[1:, cv2.CC_STAT_AREA]
                keep = np.zeros(n, bool)
                keep[1:] = areas >= r["min_share"] * areas.max()
                out = _soft(keep[lab], out)
        elif op == "box":
            x, y, w, h = r["xywh"]
            out = out.copy()
            out[y:y + h, x:x + w] = 0
        else:
            raise ValueError(f"unknown cleanup op {op}")
    return out


def _fill_holes(hard):
    """Fill background regions fully enclosed by the mask."""
    h, w = hard.shape
    ff = np.pad(hard.astype(np.uint8), 1)
    cv2.floodFill(ff, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 2)
    return (ff[1:-1, 1:-1] != 2)


def _drop_small(hard, min_px):
    n, lab, st, _ = cv2.connectedComponentsWithStats(hard.astype(np.uint8), 8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= min_px
    return keep[lab]


def composite(frame, alpha):
    al = (alpha.astype(np.float32) / 255)[..., None]
    return (frame * al + 255 * (1 - al)).astype(np.uint8)


def preview(seg, fs, out):
    sys.path.insert(0, str(ROOT / "tools"))
    from frameio import iter_frames, FPS
    from run_film import VIDEO
    d = ROOT / f"film/segments/seg{seg:04d}"
    film = {x["f"]: x["film"] for x in json.load(open(d / "qc.json"))["per_frame"]}
    want = {film[f]: f for f in fs}
    got = {}
    for idx, fr in iter_frames(VIDEO, start_s=(min(want) - 2) / FPS, end_s=(max(want) + 2) / FPS):
        if idx in want:
            got[want[idx]] = fr
    rules = load_rules().get(seg, [])
    rows = []
    for f in fs:
        fr = got[f]
        m = cv2.imread(str(d / "masks" / f"f_{f:04d}.png"), cv2.IMREAD_GRAYSCALE)
        c = clean(rules, f, m, fr)
        o = fr.copy()
        cs, _ = cv2.findContours((m > 127).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(o, cs, -1, (0, 0, 255), 4)
        t = [cv2.resize(x, (480, 270), interpolation=cv2.INTER_AREA) for x in (o, composite(fr, m), composite(fr, c))]
        for x, lab in zip(t, ("source + SAM3 mask", "before (v1.0)", "after cleanup")):
            cv2.rectangle(x, (0, 0), (479, 269), (160, 160, 160), 1)
            cv2.putText(x, lab, (8, 262), 0, 0.55, (0, 0, 200), 2)
        cv2.putText(t[0], f"seg {seg} f{f}", (8, 26), 0, 0.8, (0, 255, 255), 2)
        rows.append(np.hstack(t))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__":
    preview(int(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], sys.argv[3])
