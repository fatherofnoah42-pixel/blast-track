#!/usr/bin/env python3
"""Scale a render_runner.py atlas to a new cell size, for characters that get no skin-tone rows (bosses).

    python3 art/runners/render3d/shrink_atlas.py art/runners3d/king.png --cell 200

Runners go through make_skins.py, which also shrinks to 160 px cells. A boss is drawn bigger than a runner, so it keeps
a larger cell (200 px). This resizes the atlas with premultiplied Lanczos (no dark fringes), rescales "pivot", "chest"
and "hpx" in the JSON beside it, and sets "skins": 1. Run soften_ink.py afterwards for the outline.
"""
import argparse, json
from pathlib import Path

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument('atlas')
ap.add_argument('--cell', type=int, default=200)
args = ap.parse_args()

png = Path(args.atlas); meta_p = png.with_suffix('.json')
m = json.loads(meta_p.read_text())
C, n = args.cell, m['frames']; k = C / m['cw']
a = np.asarray(Image.open(png).convert('RGBA')).astype(np.float32)
a[..., :3] *= a[..., 3:] / 255
rows = a.shape[0] // m['ch']
s = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((C * n, C * rows), Image.LANCZOS)).astype(np.float32)
s[..., :3] = np.where(s[..., 3:] > 0, s[..., :3] * 255 / np.maximum(s[..., 3:], 1), 0)
Image.fromarray(np.clip(s, 0, 255).astype(np.uint8)).save(png, optimize=True)
m.update(cw=C, ch=C, pivot=[round(v * k, 1) for v in m['pivot']], chest=[[round(v * k, 1) for v in c] for c in m['chest']],
         hpx=round(m['hpx'] * k, 1), skins=1)
for d in m.get('dirs') or []: d['chest'] = [[round(v * k, 1) for v in c] for c in d['chest']]
meta_p.write_text(json.dumps(m, indent=1))
print(f'wrote {png} ({n} frames of {C} px), height {m["hpx"]} px')
