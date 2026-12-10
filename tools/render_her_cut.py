#!/usr/bin/env python3
"""
Option 2 (mirror/README.md): re-render the her cut from source + saved masks, with the
leak cleanup (film/cleanup.json, tools/mask_cleanup.py) and optionally her hair's reflection.

Peter's brief (check-in, Option 2): one reflection, upside down ("inverted downward"), laid
over the original on the same 1920x1080 frame, same size, no zoom or enlarged canvas.
The reflection is the whole frame flipped top-to-bottom around its horizontal centre line.

modes (C = white composite of the frame, CF = C flipped upside down, a = hair alpha):
  plain     C                                   (the v1.0 her cut, with leaks cleaned)
  multiply  C * CF / 255                        both visible, darker where they cross
  over      a*src + (1-a)*CF                    original hair on top of its reflection
  blend     (C + CF) / 2                        each at half strength, ghostly

Segments are the her-cut list (film/her_cut/index.csv), in film order. Film indices with no
picture (damaged source, seg 114) repeat the previous frame, as tools/run_film.encode does.

Usage:
  python tools/render_her_cut.py --mode multiply                      # full cut
  python tools/render_her_cut.py --mode over --segs 224,607 --cap 96 --out x.mp4
  --frames DIR   also save every output frame (PNG; --jpg for JPEG q95) as DIR/cNNNNNN.png
  --every N      with --frames, save only every Nth frame
  --resume       after an interrupted run: reuse fully saved segments from --frames (step 5)
"""
import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from frameio import iter_frames, FPS, FFMPEG  # noqa: E402
from mask_cleanup import load_rules, clean  # noqa: E402

VIDEO = str(ROOT / "Pocahontas (1995) BDrip 1080p ENG-ITA MultiSub x264 blyuray -Shiv@.mkv")
SEGS = ROOT / "film" / "segments"
SHOTS = ROOT / "shots" / "shots_v1.csv"
MODES = ("plain", "multiply", "over", "blend")


def render(mode, frame, alpha):
    a = (alpha.astype(np.float32) / 255)[..., None]
    c = frame * a + 255 * (1 - a)
    if mode == "plain":
        out = c
    elif mode == "multiply":
        out = c * c[::-1] / 255
    elif mode == "over":
        out = frame * a + (1 - a) * c[::-1]
    elif mode == "blend":
        out = (c + c[::-1]) / 2
    else:
        raise ValueError(mode)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def seg_frames(row, cap=None):
    """Yield (film_idx, 1-based seg frame or None if missing, source frame or None)."""
    s, e = int(row["start_frame"]), int(row["end_frame"])
    if cap:
        e = min(e, s + cap - 1)
    q = json.load(open(SEGS / f"seg{int(row['seg']):04d}" / "qc.json"))
    by_film = {x["film"]: x["f"] for x in q.get("per_frame", [])}
    got = {}
    for idx, fr in iter_frames(VIDEO, start_s=max(s - 2, 0) / FPS, end_s=(e + 2) / FPS):
        if s <= idx <= e:
            got[idx] = fr
    for idx in range(s, e + 1):
        yield idx, by_film.get(idx), got.get(idx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=MODES, required=True)
    ap.add_argument("--segs", help="comma list; default = every her-cut segment")
    ap.add_argument("--cap", type=int, help="max frames per segment (samples)")
    ap.add_argument("--out", help="mp4 path; default mirror/out/Pocahontas_her_cut_<mode>.mp4")
    ap.add_argument("--frames", help="directory to save every output frame")
    ap.add_argument("--jpg", action="store_true")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--no-clean", action="store_true", help="skip film/cleanup.json (v1.0 masks)")
    ap.add_argument("--resume", action="store_true",
                    help="with --frames (PNG, every 1): segments whose frames are all saved are encoded "
                         "from disk instead of re-rendered")
    a = ap.parse_args()

    shots = {int(r["seg"]): r for r in csv.DictReader(open(SHOTS))}
    cut = [int(r["seg"]) for r in csv.DictReader(open(ROOT / "film" / "her_cut" / "index.csv"))]
    segs = [int(x) for x in a.segs.split(",")] if a.segs else cut
    rules = {} if a.no_clean else load_rules()
    out = Path(a.out or ROOT / "mirror" / "out" / f"Pocahontas_her_cut_{a.mode}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    fdir = Path(a.frames) if a.frames else None
    if fdir:
        fdir.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen([FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                          "-s", "1920x1080", "-framerate", "24000/1001", "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-g", "48", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    n, t0, last = 0, time.time(), None
    log = []
    for k, seg in enumerate(segs):
        d = SEGS / f"seg{seg:04d}"
        segrules = rules.get(seg, [])
        n0 = n
        row = shots[seg]
        L = int(row["end_frame"]) - int(row["start_frame"]) + 1
        if a.cap:
            L = min(L, a.cap)
        if a.resume and fdir and a.every == 1 and not a.jpg and \
                all((fdir / f"c{i:06d}.png").exists() for i in range(n, n + L)):
            # frames saved by an earlier, interrupted run: encode them as they are
            for i in range(n, n + L):
                last = cv2.imread(str(fdir / f"c{i:06d}.png"))
                if last is None:
                    sys.exit(f"unreadable saved frame c{i:06d}.png; delete it and rerun")
                p.stdin.write(last.tobytes())
            n += L
            log.append({"seg": seg, "cut_start": n0, "frames": L, "cleaned": bool(segrules), "resumed": True})
            continue
        for idx, f, fr in seg_frames(row, a.cap):
            if fr is not None and f is not None:
                m = cv2.imread(str(d / "masks" / f"f_{f:04d}.png"), cv2.IMREAD_GRAYSCALE)
                if m is None:
                    m = np.zeros(fr.shape[:2], np.uint8)
                elif segrules:
                    m = clean(segrules, f, m, fr)
                last = render(a.mode, fr, m)
            elif last is None:
                last = np.full((1080, 1920, 3), 255, np.uint8)
            p.stdin.write(last.tobytes())
            if fdir and n % a.every == 0:
                cv2.imwrite(str(fdir / f"c{n:06d}.{'jpg' if a.jpg else 'png'}"), last,
                            [cv2.IMWRITE_JPEG_QUALITY, 95] if a.jpg else [cv2.IMWRITE_PNG_COMPRESSION, 3])
            n += 1
        log.append({"seg": seg, "cut_start": n0, "frames": n - n0, "cleaned": bool(segrules)})
        if k % 10 == 0 or k == len(segs) - 1:
            el = time.time() - t0
            print(f"[{k + 1}/{len(segs)}] seg {seg}  {n} frames  {n / el:.1f} fps  {el / 60:.1f} min", flush=True)
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    json.dump({"mode": a.mode, "frames": n, "segments": log, "seconds": round(time.time() - t0)},
              open(out.with_suffix(".json"), "w"), indent=1)
    print("wrote", out, n, "frames")


if __name__ == "__main__":
    main()
