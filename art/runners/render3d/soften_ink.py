#!/usr/bin/env python3
"""Turn a heavy black-ink runner atlas into a clean, readable one at game size.

    python3 art/runners/render3d/soften_ink.py art/runners3d/jogger.png [--line 1.7] [--dark 0.38]

The first 3D runner renders used a thick inverted-hull outline. At the size the game draws them (about 35-45 px tall)
that outline plus the black creases it leaves inside the body (arm against torso, leg against leg) merge into a dark
blob, and a crowd of runners becomes one black mass. This rewrites every frame in place (the original is kept as <kind>.ink.bak.png):

  1. finds the ink (near-black, neutral pixels) and removes it: ink inside the body is painted over with the colour
     of the nearest body pixel; ink around the outside is dropped from the silhouette;
  2. draws a new thin outline around the silhouette, coloured as a darker shade of the body part it touches
     ("sel-out", as in Clash of Clans / Kingdom Rush sprites) instead of flat black;
  3. works at 3x resolution and scales back, so edges stay anti-aliased.

Needs Pillow, numpy, scipy. The JSON beside the atlas does not change (cell size, pivot and chest points stay).
"""
import argparse, hashlib, shutil
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
ap.add_argument('atlas', nargs='+')
ap.add_argument('--cell', type=int, default=0, help='cell size in px (default: read from the JSON beside the atlas)')
ap.add_argument('--line', type=float, default=1.7, help='new outline width in atlas pixels')
ap.add_argument('--dark', type=float, default=0.38, help='outline brightness as a fraction of the body colour it touches')
ap.add_argument('--ink', type=int, default=42, help='a pixel whose brightest channel is below this counts as ink')
ap.add_argument('--lift', type=float, default=1.06, help='brightness lift for the body, since the dark ink no longer frames it')
args = ap.parse_args()

UP = 3


def fix_cell(cell):
    if cell[..., 3].max() == 0: return cell
    h, w = cell.shape[:2]
    im = Image.fromarray(cell).resize((w * UP, h * UP), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    rgb, al = a[..., :3], a[..., 3] / 255
    mx = rgb.max(2); mn = rgb.min(2)
    # ink: near-black and close to neutral; un-premultiplied edge pixels can be dark too, so only trust solid-ish pixels
    ink = (al > 0.35) & (mx < args.ink) & (mx - mn < 26)
    solid = al > 0.5
    body = solid & ~ink
    body = ndi.binary_opening(body, iterations=1)
    # holes in the body (interior creases) become body again; ink touching the outside does not
    filled = ndi.binary_fill_holes(ndi.binary_closing(body, iterations=UP * 2)) & solid
    # thin bits of ink between two body parts that open to the outside (between the legs) are left out: fine at game size
    # recolour: every pixel takes the colour of the nearest true body pixel
    _, (iy, ix) = ndi.distance_transform_edt(~body, return_indices=True)
    col = rgb[iy, ix] * args.lift
    # new silhouette, smoothed
    sil = ndi.gaussian_filter(filled.astype(np.float32), UP * 0.45)
    sil = np.clip((sil - 0.5) * 3 + 0.5, 0, 1)
    # outline ring: a band just outside the silhouette, coloured as a dark shade of the touching body colour
    r = args.line * UP
    dist_out = ndi.distance_transform_edt(sil < 0.5)
    ring = np.clip(r + 0.5 * UP - dist_out, 0, UP) / UP
    ring = np.maximum(ring - sil, 0)
    _, (jy, jx) = ndi.distance_transform_edt(~filled, return_indices=True)
    dark = col[jy, jx] * args.dark
    # mix toward a warm near-black so pale parts (white socks) still get a visible edge
    dark = dark * 0.75 + np.array([28, 20, 24]) * 0.25
    out_rgb = col * sil[..., None] + dark * ring[..., None]
    out_a = np.clip(sil + ring, 0, 1)
    with np.errstate(invalid='ignore', divide='ignore'):
        out_rgb = np.where(out_a[..., None] > 0, out_rgb / np.maximum(out_a[..., None], 1e-6), 0)
    out = np.dstack([np.clip(out_rgb, 0, 255), out_a * 255]).astype(np.uint8)
    # premultiply for a clean downscale, then un-premultiply
    pm = out.astype(np.float32); pm[..., :3] *= pm[..., 3:] / 255
    small = np.asarray(Image.fromarray(pm.astype(np.uint8)).resize((w, h), Image.LANCZOS)).astype(np.float32)
    sa = small[..., 3:]
    small[..., :3] = np.where(sa > 0, small[..., :3] * 255 / np.maximum(sa, 1), 0)
    return np.clip(small, 0, 255).astype(np.uint8)


for path in map(Path, args.atlas):
    import json
    meta = path.with_suffix('.json')
    cw = args.cell or (json.loads(meta.read_text())['cw'] if meta.exists() else 160)
    bak = path.with_name(path.stem + '.ink.bak.png'); done = path.with_name(path.stem + '.ink.done')
    # start from the original, so re-running with new settings is safe; but if the atlas is no longer our own last output
    # (a fresh render replaced it), it becomes the new original
    sha = hashlib.sha1(path.read_bytes()).hexdigest()
    if not bak.exists() or not done.exists() or done.read_text().strip() != sha: shutil.copy(path, bak)
    src = np.array(Image.open(bak).convert('RGBA'))
    out = src.copy()
    H, W = src.shape[:2]
    for y in range(0, H, cw):
        for x in range(0, W, cw):
            out[y:y + cw, x:x + cw] = fix_cell(src[y:y + cw, x:x + cw])
    Image.fromarray(out).save(path, optimize=True)
    done.write_text(hashlib.sha1(path.read_bytes()).hexdigest())
    print('wrote', path, f'({W // cw} x {H // cw} cells), original kept as', bak.name)
