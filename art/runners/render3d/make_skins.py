#!/usr/bin/env python3
"""Add the three skin tones to a rendered runner atlas (rows: light, medium, deep), like the painted runners.

    python3 art/runners/render3d/make_skins.py art/runners3d/jogger.png

Reuses the skin mask and Lab colour shift from ../gen_runners.py (same target tones), but measures the base skin
colour from the render itself, since a generated 3D texture won't match the painted reference exactly.
Overwrites <kind>.png with 3 rows (3 per direction for a --dirs atlas) and sets "skins": 3 in <kind>.json. Needs pillow numpy scipy scikit-image.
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
    # one cell row at a time: gr.skin_mask blanks fixed pixel rows (the painted reference sheet's name labels), which
    # would hit the lower rows of a tall multi-direction atlas
    ch0 = meta['ch']
    m = np.concatenate([gr.skin_mask(rgb[y:y + ch0]) for y in range(0, rgb.shape[0], ch0)], axis=0) & (a > .9)
    if m.sum() < 50:
        print('no skin-coloured pixels found; writing three identical rows'); rows = [im] * 3
    else:
        base = tuple(int(v) for v in np.median(rgb[m], axis=0) * 255)
        dark = rgb[(a > .9) & (rgb.sum(-1) < .45)]
        if len(dark): gr.INK = tuple(int(v) for v in np.median(dark, axis=0) * 255)   # this render's outline colour
        print('base skin', base, 'outline', gr.INK, 'skin pixels', int(m.sum()))
        rows = []
        for name, target, kL in gr.SKINS:
            if target is None:   # light row: the painted runners' light skin, unless the model is already that light
                if sum(abs(x - y) for x, y in zip(base, gr.BASE_SKIN)) < 30: rows.append(im); continue
                target = gr.BASE_SKIN
            out = gr.shift_lab(rgb, m, base, target, kL, .8); gr.edge_blend(rgb, out, m, base, target, 2, .12)
            rows.append(np.dstack([out, a]))
    # an atlas rendered from several directions (render_runner.py --dirs) has one row per direction: give each direction
    # its three skin rows, direction by direction (row = direction * 3 + skin)
    D = len(meta.get('dirs') or [0]); ch = im.shape[0] // D
    sheet = np.concatenate([r[d * ch:(d + 1) * ch] for d in range(D) for r in rows], axis=0)
    img = Image.fromarray((np.clip(sheet, 0, 1) * 255).astype(np.uint8))
    # shrink cells to the size the game actually draws (about 90 px tall on a phone), with headroom for high-DPI screens
    if CELL and meta['cw'] > CELL:
        f = CELL / meta['cw']
        img = img.resize((round(img.width * f), round(img.height * f)), Image.LANCZOS)
        meta['cw'] = meta['ch'] = CELL; meta['hpx'] = round(meta['hpx'] * f, 1)
        meta['pivot'] = [round(v * f, 1) for v in meta['pivot']]; meta['chest'] = [[round(v * f, 1) for v in c] for c in meta.get('chest', [])]
        for d in meta.get('dirs') or []: d['chest'] = [[round(v * f, 1) for v in c] for c in d['chest']]
    img.save(path, optimize=True)
    meta['skins'] = 3; meta_p.write_text(json.dumps(meta, indent=1))
    print('wrote', path, sheet.shape[1], 'x', sheet.shape[0])


CELL = 160
if __name__ == '__main__':
    args = sys.argv[1:]
    if '--cell' in args: i = args.index('--cell'); CELL = int(args[i + 1]); del args[i:i + 2]
    for p in args: main(p)
