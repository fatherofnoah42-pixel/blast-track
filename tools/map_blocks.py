#!/usr/bin/env python3
"""Find the scenery painted on a map background (trees, rocks, signs, rails, landmarks) so devices can't be built on it.

    python3 tools/map_blocks.py            # every map in maps/ that has a background image, plus the park map
    python3 tools/map_blocks.py c1l2       # just one

The map editor scatters its trees and props while painting the preview image; the exported map file doesn't list
them, so the game can't know where they are. This reads the background image instead: plain ground (grass, snow) is
smooth and close to one colour, painted scenery has outlines, shading and other colours. Per map it
  1. measures the plain ground: the median colour of the smoothest pixels off the track;
  2. marks pixels whose local detail (edge strength) or colour distance from that ground is high;
  3. cleans up: drops specks smaller than a small bush, fills small holes inside an object, grows the edge a little;
  4. leaves out the track itself (the game already keeps devices off it).
It writes maps/<id>.blocks.png: one pixel per 10 x 10 map pixels, black = scenery (no building). The game embeds it
(tools/embed.py). You can touch the PNG up by hand (paint black to block, white to free) and rebuild; running this
script again overwrites it. A preview with the scenery tinted red goes to /tmp/<id>.blocks.jpg so you can check it.
Needs numpy, scipy, scikit-image, Pillow.
"""
import json, math, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import color
from skimage.morphology import convex_hull_image

ROOT = Path(__file__).resolve().parents[1]; MAPS = ROOT / 'maps'
CELL = 10            # map pixels per mask pixel
EDGE, COLOUR = 40, 32  # thresholds: local edge strength (Lab L, Sobel, 17 px average) and colour distance from the ground


def park_route():   # same as IMG_MAPS.park.routes in tools/script.js
    p = [[-40, 150], [100, 157], [600, 170], [1282, 179]]
    for a in range(-80, 81, 10): r = math.radians(a); p.append([1282 + 143 * math.cos(r), 322 + 143 * math.sin(r)])
    p += [[1282, 465], [260, 470]]
    for a in range(-100, -261, -10): r = math.radians(a); p.append([260 + 150 * math.cos(r), 620 + 150 * math.sin(r)])
    p += [[260, 770], [1000, 769], [1300, 775], [1380, 792], [1460, 815], [1530, 849], [1600, 865]]
    return [(p, 124)]


def forge_routes(fm):
    node = {n['id']: n for n in fm['nodes']}
    return [([(node[r['from']]['x'], node[r['from']]['y'])] + [(q['x'], q['y']) for q in r['points']] + [(node[r['to']]['x'], node[r['to']]['y'])], r.get('width', 54) + 26)
            for r in fm['roads'] if r['from'] in node and r['to'] in node]


def track_mask(shape, routes):
    h, w = shape; yy, xx = np.mgrid[0:h, 0:w]; m = np.zeros(shape, bool)
    for pts, width in routes:
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            dx, dy = x2 - x1, y2 - y1; L = dx * dx + dy * dy or 1
            t = np.clip(((xx - x1) * dx + (yy - y1) * dy) / L, 0, 1)
            m |= np.hypot(xx - x1 - dx * t, yy - y1 - dy * t) < width / 2
    return m


def scenery(img, track):
    lab = color.rgb2lab(np.asarray(img.convert('RGB')).astype(float) / 255); L = lab[..., 0]
    edge = ndi.uniform_filter(np.hypot(ndi.sobel(L, 0), ndi.sobel(L, 1)), 17)
    free = ~track
    smooth = free & (edge < np.percentile(edge[free], 40))
    ground = np.median(lab[smooth], axis=0)
    dist = ndi.uniform_filter(np.linalg.norm(lab - ground, axis=-1), 9)
    m = ((edge > EDGE) | (dist > COLOUR)) & free
    m = ndi.binary_opening(m, iterations=2); m = ndi.binary_closing(m, iterations=4)
    lb, n = ndi.label(m); size = ndi.sum(m, lb, range(1, n + 1))
    m = np.isin(lb, np.nonzero(size >= 900)[0] + 1)                       # specks (pebbles, flower dots) stay buildable
    # fill the inside of an object (the gaps in a seal or a tree crown), but not a long strip of ground that happens to be
    # walled in (the snow between two rails): a hole is filled when it is small, or compact and not too big
    holes = ndi.binary_fill_holes(m) & ~m; hl, hn = ndi.label(holes)
    for i, sl in enumerate(ndi.find_objects(hl), 1):
        hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start; area = (hl[sl] == i).sum()
        if area < 15000 or (area < 80000 and max(hh, ww) < 3 * min(hh, ww)): m[sl] |= hl[sl] == i
    # a round object with gaps in its rim (a seal whose ring is broken by lettering) has no hole to fill: fill its outline
    # (convex hull) when it is compact and not too big; long rows of trees or rails are left as they are
    lb, n = ndi.label(m)
    for i, sl in enumerate(ndi.find_objects(lb), 1):
        hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if hh * ww < 90000 and max(hh, ww) < 2 * min(hh, ww): m[sl] |= convex_hull_image(lb[sl] == i)
    return ndi.binary_dilation(m, iterations=6) & free


# art the map editor always paints for a level (its chapter-art.js, drawn at 2.5x), in map pixels: shapes too faint for
# the detector. Level 1: the Satoshi seal, drawImage(seal, 4, 150, 98, 98) -> a circle
EDITOR_ART = {1: [('circle', 132.5, 497.5, 125)]}


def run(mid, img_path, routes, level=None):
    img = Image.open(img_path); track = track_mask((img.height, img.width), routes); m = scenery(img, track)
    yy, xx = np.mgrid[0:img.height, 0:img.width]
    for kind, cx, cy, r in EDITOR_ART.get(level, []): m |= (np.hypot(xx - cx, yy - cy) < r) & ~track
    h, w = math.ceil(img.height / CELL), math.ceil(img.width / CELL)
    pad = np.zeros((h * CELL, w * CELL), bool); pad[:img.height, :img.width] = m
    cells = pad.reshape(h, CELL, w, CELL).mean(axis=(1, 3)) > .3
    Image.fromarray(np.where(cells, 0, 255).astype(np.uint8)).convert('1').save(MAPS / f'{mid}.blocks.png')
    a = np.asarray(img.convert('RGB')).copy(); big = np.repeat(np.repeat(cells, CELL, 0), CELL, 1)[:img.height, :img.width]
    a[big] = (a[big] * .45 + np.array([255, 0, 60]) * .55).astype(np.uint8); Image.fromarray(a).save(f'/tmp/{mid}.blocks.jpg', quality=80)
    print(f'{mid}: {cells.mean() * 100:.0f}% of the map is scenery -> maps/{mid}.blocks.png (preview /tmp/{mid}.blocks.jpg)')


def park_image():
    import base64, re
    s = (ROOT / 'tools' / 'script.js').read_text(encoding='utf-8')
    p = Path('/tmp/park_bg.jpg'); p.write_bytes(base64.b64decode(re.search(r"const PARK_IMG = 'data:image/jpeg;base64,([^']+)';", s).group(1))); return p


if __name__ == '__main__':
    want = set(sys.argv[1:])
    for f in sorted(MAPS.glob('*.json')):
        mid = f.stem; bg = next((MAPS / f'{mid}.{e}' for e in ('jpg', 'jpeg', 'png', 'webp') if (MAPS / f'{mid}.{e}').exists()), None)
        if bg and (not want or mid in want): fm = json.loads(f.read_text(encoding='utf-8')); run(mid, bg, forge_routes(fm), fm.get('level'))
    if not want or 'park' in want: run('park', park_image(), park_route())
