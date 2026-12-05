#!/usr/bin/env python3
"""Add the three skin tones to a rendered runner atlas (rows: light, medium, deep), like the painted runners.

    python3 art/runners/render3d/make_skins.py art/runners3d/jogger.png

Reuses the skin mask and Lab colour shift from ../gen_runners.py (same target tones), but measures the base skin
colour from the render itself, since a generated 3D texture won't match the painted reference exactly.
Overwrites <kind>.png with 3 rows and sets "skins": 3 in <kind>.json. Needs pillow numpy scipy scikit-image.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gen_runners as gr   # noqa: E402  (main() only runs when gen_runners is executed directly)


def main(path):
    path = Path(path); meta_p = path.with_suffix('.json'); meta = json.loads(meta_p.read_text())
    if meta.get('skins', 1) > 1: print('already has skins:', path); return
    im = np.asarray(Image.open(path).convert('RGBA')).astype(float) / 255
    rgb, a = im[..., :3], im[..., 3]
    m = gr.skin_mask(rgb) & (a > .9)
    if m.sum() < 50:
        print('no skin-coloured pixels found; writing three identical rows'); rows = [im] * 3
    else:
        base = tuple(int(v) for v in np.median(rgb[m], axis=0) * 255)
        dark = rgb[(a > .9) & (rgb.sum(-1) < .45)]
        if len(dark): gr.INK = tuple(int(v) for v in np.median(dark, axis=0) * 255)   # this render's outline colour
        print('base skin', base, 'outline', gr.INK, 'skin pixels', int(m.sum()))
        rows = []
        for name, target, kL in gr.SKINS:
            if target is None: rows.append(im); continue
            out = gr.shift_lab(rgb, m, base, target, kL, .8); gr.edge_blend(rgb, out, m, base, target, 2, .12)
            rows.append(np.dstack([out, a]))
    sheet = np.concatenate(rows, axis=0)
    Image.fromarray((np.clip(sheet, 0, 1) * 255).astype(np.uint8)).save(path, optimize=True)
    meta['skins'] = 3; meta_p.write_text(json.dumps(meta, indent=1))
    print('wrote', path, sheet.shape[1], 'x', sheet.shape[0])


if __name__ == '__main__':
    for p in sys.argv[1:]: main(p)
