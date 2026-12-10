# Option 2 — Her cut: no horizon line, plus her hair's reflection

**Status:** in progress (started 2026-12-10). Full renders are running (step 5).
**Brief:** the check-in with Peter (`../../Option 2/CheckIn_Peter_QuantumErasure_Options.docx`) about the 30-minute her cut (`film/her_cut/`, release v1.0).

![reflection concept](img/06_reflection_concept.jpg)

## What Peter asked for

| # | Request (meeting) | What it means here |
|---|---|---|
| 1 | "The blank screen behind her hair has a horizon line. I for sure want that gone. We're not recreating space here." "Make it completely flat in the background." | Find what draws a line or landscape across the white, and remove it so the background is flat white |
| 2 | "Replicate her hair dancing, but I want the hair dancing to be a reflection… it's doubled." "Just one for now." "Inverted downward." | One reflection of her hair, flipped **upside down** |
| 3 | "Don't make the screen larger." "Overlay… the reflection on top of each other." Small hair in a corner: "it's fine for it to be here the same size." | Same 1920×1080 frame and same size, with no zoom or recentering. The reflection is the whole frame flipped around its horizontal centre line and laid over the original |
| — | Hair vs no-hair timeline listing | **Not in this PR** (decided 2026-12-10) |

## Decisions (asked 2026-12-10)

| Question | Answer |
|---|---|
| How hair and reflection combine where they overlap | **Render samples of 2–3 variants first.** After seeing them: **render all three in full** (multiply, original-over, 50/50 blend) so Peter can choose |
| Reflection axis | **Upside down, around the frame's horizontal centre** |
| Horizon fix scope | **Fix the masks and update both cuts**: a cleaned plain her cut (v1.1) as well as the mirrored ones |
| Timeline listing | Not now |

## Layout

| Path | What |
|---|---|
| `tools/mask_cleanup.py` | Leak cleanup rules applied to saved masks at render time, plus a before/after preview mode |
| `film/cleanup.json` | The per-segment cleanup rules, each with a `why` |
| `tools/render_her_cut.py` | Re-renders the her cut from source + masks + cleanup, in modes `plain`, `multiply`, `over` and `blend`. It saves every output frame |
| `checks/horizon_scan*.py`, `checks/leak_scan.py`, `checks/horizon_sheet.py`, `checks/seg_inspect.py` | The scans and inspection sheets from steps 1–2 |
| `mirror/*.csv` | Scan results |
| `mirror/img/` | Images for this README |
| `mirror/samples/` | Sample reels, about 3 s from each of 8 segments per mode, plus `sample_grid_2x2.mp4`. The videos and frames are local only |
| `mirror/out/` | Full renders and every frame (`frames_<mode>/cNNNNNN.png`). Local only, too large for GitHub |

---

## Step 1 — Finding the "horizon line"

The her cut was scanned three ways, at 480×270, all 44,703 frames:

| Scan | Looks for | Result |
|---|---|---|
| `checks/horizon_scan.py` | Rows where non-white pixels span more than 35% of the width in a thin band | 574 frames. **All were wide hair** (sheet below), not lines |
| `checks/horizon_scan_faint.py` | Faint near-white lines (value under 246) away from the hair | **0 frames.** The background is uniform (250,253,251) in every frame; there is no faint line or gradient in the white |
| `checks/horizon_scan_edge.py` | Straight horizontal edges where hair stops dead | 57 short runs. Two were real: **seg 286** and **seg 682** (second sheet) |

![wide-row candidates: all hair](img/01_horizon_candidates.jpg)

![straight-edge candidates](img/02_straight_edges.jpg)

So the "horizon" isn't a line in the white. **The masks let parts of the background through**: water, sky, cliffs and Meeko. Where that happens, a slice of landscape appears behind the hair with a horizontal edge. Seg 682 (cut f21494) is the clearest: in the *Colors of the Wind* swirl, the mask covers the whole frame of water and sky with a horizon gradient.

`checks/leak_scan.py` then measured, per frame, how much of the shown picture is **light** (value over 90 after a 5-px erosion; her hair is near-black). 20 segments had light frames:

![leak candidates](img/03_leak_candidates.jpg)

Each was checked against the source with `checks/seg_inspect.py`:

| Seg | What's in the mask | Verdict |
|---|---|---|
| **682** | *Colors of the Wind* swirl: f38–56 the whole frame (water, sky, face); f57–99 horizontal water streaks under the hair | **Leak: the horizon** |
| **232** | Meeko on her head (f57–90), waterfall spray (f42–54) | **Leak** |
| **607** | John Smith's helmet on her head (f5–10) | **Leak** |
| **290** | Foliage only, before she rises (f7–8) | **Leak** |
| **292** | Meeko's head and striped tail beside her face (f26–31) | **Leak** |
| **1161** | Sunset dissolve: the black cliff under her face (f1–73) | **Leak**, with a flat top edge, another "horizon" |
| **697** | Eagle-to-face dissolve: the eagle's head (f18–30) | **Leak** |
| **691** | Underwater turmoil: lit water splashes (f11–30) | **Leak** |
| 499, 501 | Her hair seen through mist | **Kept**: it's her hair, the mist is painted over it |
| 286 | Straight edge where her hair falls behind her shoulder | **Kept**: real hair |
| 1299, 1300, 1302, 237, 681, 497, 1246, 164 | Hair in tinted light (brown, teal, yellow, purple) | **Kept** |

![seg 499 kept: hair through mist](img/04i_kept_seg499_mist.jpg)

![seg 286 kept: hair edge](img/04j_kept_seg286_hair_edge.jpg)

## Step 2 — Removing the leaks (`film/cleanup.json`)

The leaks sit **inside instances the identity classifier correctly scored as hers** (P≈0.99; for example, seg 232's Meeko is part of hair track 40). A track `drop` in `film/overrides.json` would remove her hair too. So nothing was rerun in SAM3. Instead, rules in `film/cleanup.json` are applied to the saved masks at render time. The masks on disk are unchanged, so v1.0 can always be rebuilt with `--no-clean`.

| op | Does | Used for |
|---|---|---|
| `blank` | Mask → 0 | 682 f38–56 (whole-frame leak), 290 f7–8 (foliage only) |
| `dark max_v` | Keep only mask pixels whose source value is ≤ `max_v` (her hair is near-black). It closes small gaps, refills enclosed holes so the blue highlight lines in the hair stay, and can open by `open` px to drop thin ink outlines | 232 (hair V≈5, Meeko V≥24 → `max_v 15`), 607, 292, 697, 691 |
| `bright min_v` | The reverse, for tinted scenes where the hair is lit and the leak is a black silhouette | 1161 (the cliff) |
| `components min_share` | Keep connected blobs at least `min_share` × the largest | 682 water streaks; leftover fragments in 232, 292, 697 |
| `box xywh` | Erase a rectangle | Tried on 292 and **dropped**: it cut her crown along a straight vertical line, which is the kind of artifact this step removes |

Preview any segment with `python tools/mask_cleanup.py SEG f1,f2 out.jpg`, which shows the source with the SAM3 outline, then v1.0, then after cleanup.

**Seg 682, the horizon.** f38 and f50 are now blank; f60's water streaks are gone. f75 still has a cross-hatched band where the water streak touches the hair; it's accepted, since it's attached to the hair and follows its shape.
![682](img/04a_cleanup_seg682_horizon.jpg)

**Seg 232, Meeko**
![232](img/04b_cleanup_seg232_meeko.jpg)

**Seg 607, helmet**
![607](img/04c_cleanup_seg607_helmet.jpg)

**Seg 292, Meeko's tail.** His stripes are as dark as her hair (V 16), so it's the dark rule plus dropping small components.
![292](img/04d_cleanup_seg292_meeko_tail.jpg)

**Seg 290, foliage**
![290](img/04e_cleanup_seg290_foliage.jpg)

**Seg 1161, cliff**
![1161](img/04f_cleanup_seg1161_cliff.jpg)

**Seg 697, eagle**
![697](img/04g_cleanup_seg697_eagle.jpg)

**Seg 691, water**
![691](img/04h_cleanup_seg691_water.jpg)

## Step 3 — Renderer (`tools/render_her_cut.py`)

- Reads the source through `tools/frameio.py` (never OpenCV; see docs/01 step 6) for each her-cut segment in `film/her_cut/index.csv` order.
- Loads that frame's saved mask, applies the cleanup and composites.
- Film indices with no picture (seg 114, the damaged span) repeat the previous frame, as `run_film.encode` does, so the cut length matches v1.0 exactly: **44,703 frames**.
- Output is x264 CRF 18, yuv420p, 23.976 fps, no audio. The frame count, time and cleaned segments are logged to `<out>.json`.

Modes, where `C` is the white composite, `CF` is `C` flipped upside down and `a` is the hair alpha:

| Mode | Formula | Look |
|---|---|---|
| `plain` | `C` | v1.0 with the leaks removed |
| `multiply` | `C·CF/255` | Both visible; darker where they cross, like stacked transparencies. White × white stays white |
| `over` | `a·src + (1−a)·CF` | The real hair intact on top, the reflection behind |
| `blend` | `(C+CF)/2` | Each at half strength: translucent grey hair, solid only where they overlap |

The ComfyUI and SAM3 masks from phase 03 are reused as they are. This step is pure compositing, so ComfyUI isn't needed.

## Step 4 — Samples

`render_her_cut.py --segs 224,1034,292,607,682,290,1161,499 --cap 72`, with 532 frames per mode, every frame saved in `mirror/samples/frames_<mode>/`. The comparison reel is `mirror/samples/sample_grid_2x2.mp4`.

![variants](img/05_variants_sheet.jpg)

Notes:
- Her hair is mostly near-black, so **multiply** and **over** look almost the same. They differ only on tinted or translucent hair (499 mist, 1161 sunset).
- Big close-ups (292) fill most of the frame once doubled. Small hair in a corner stays small and doubles in place (1034), as Peter asked.
- The 682 sample is blank, because its first 72 frames are the swirl that step 2 blanked.

## Step 5 — Full renders

Started 2026-12-10, four processes in parallel (plain at about 6 fps alone; each mirror mode at about 3.5 fps with all four running):

```
python tools/render_her_cut.py --mode plain    --out mirror/out/Pocahontas_her_cut_v1.1_clean.mp4   --frames mirror/out/frames_plain
python tools/render_her_cut.py --mode multiply --out mirror/out/Pocahontas_her_cut_mirror_multiply.mp4 --frames mirror/out/frames_multiply
python tools/render_her_cut.py --mode over     --out mirror/out/Pocahontas_her_cut_mirror_over.mp4     --frames mirror/out/frames_over
python tools/render_her_cut.py --mode blend    --out mirror/out/Pocahontas_her_cut_mirror_blend.mp4    --frames mirror/out/frames_blend
```

Results are added below as each one finishes.

### 5a. Too slow in parallel, so multiply and blend are derived instead

With four renders running, each ran at about **1 fps**, roughly 11 h for the mirrored ones. `multiply` and `blend` depend only on the white composite C, so they don't need the source. `tools/derive_mirror.py` builds them from `frames_plain/` with a worker pool: `C·CF/255` and `(C+CF)/2`, the same formulas as `render_her_cut.render`. The multiply and blend renders were stopped at 3,067 frames each. `over` also needs the hair alpha, so it keeps rendering from source.

### 5b. Plain render stopped on low memory, so the renderer is now resumable

At about 02:50 the machine ran low on memory (2.5 GB free), and Claude Code's background-task reaper stopped the plain render at **26,870 / 44,703** frames, along with the derive step waiting on it. The `over` render (a detached process) kept running. This is the same memory pressure as phase 03 (film/README).

`render_her_cut.py --resume` now encodes every segment whose frames are all already in `--frames` straight from disk, and re-renders only the rest. A segment cut off mid-write is incomplete, so it's re-rendered in full. Tested on 2 segments with one deleted frame: the complete segment was reused, the other re-rendered, and the decoded output was **frame-for-frame identical** (framemd5) to an uninterrupted run.

Restart, once memory allows:
```
python tools/render_her_cut.py --mode plain --out mirror/out/Pocahontas_her_cut_v1.1_clean.mp4 --frames mirror/out/frames_plain --resume
python tools/derive_mirror.py --workers 4
```

## Open issues

- Seg 682 f57–99 still has a water band attached to the hair on some frames (f75).
- The leak scan only catches **light** leaks. A dark leak, such as a black rock in a night scene, wouldn't be flagged. None was seen in the sheets, but they weren't checked one by one.
- The white is (250,253,251) after yuv420p limited-range encoding, the same as v1.0. It's flat, but not pure 255.
