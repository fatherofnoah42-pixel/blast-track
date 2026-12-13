"""Build the optional chapter feedback atlas and audio clips from unpacked packs.

Install Pillow, numpy and soundfile>=0.13 with MP3 support. Pass the roots of
Bastion Road, Tiny Swords and a directory containing both Kenney OGG packs.
The delivered atlas is used only inside Blast Track. Keep source packs local.
"""
from pathlib import Path
import json
import sys

import numpy as np
import soundfile as sf
from PIL import Image, ImageFilter

ART = Path(__file__).resolve().parents[1] / 'art'
RATE = 44100
CUES = {
    'back': 'back_002', 'toggle': 'toggle_004', 'tick': 'tick_002',
    'open': 'open_001', 'close': 'close_001', 'freeze': 'impactGlass_light_001',
    'mining': 'impactMining_002',
    'glitch': [('glitch_004', 0, .68), ('glitch_002', 63, .68), ('glitch_001', 103, .55)],
    'snow': [('footstep_snow_001', 0, 1), ('footstep_snow_003', 192, .85),
             ('footstep_snow_000', 363, .64)],
}


def audio(src):
    files = {p.stem: p for p in src.rglob('*.ogg')}
    for key, parts in CUES.items():
        if isinstance(parts, str):
            parts = [(parts, 0, 1)]
        mix = np.zeros(0)
        for stem, ms, level in parts:
            x, rate = sf.read(files[stem], always_2d=True)
            assert rate == RATE
            x = x.mean(axis=1)
            x /= np.max(np.abs(x))
            start = round(ms * RATE / 1000)
            end = start + len(x)
            mix = np.pad(mix, (0, max(0, end - len(mix))))
            mix[start:end] += x * level
        active = np.flatnonzero(np.abs(mix) > .002)
        mix = mix[max(0, active[0]-90):active[-1]+800]
        mix *= .7 / np.max(np.abs(mix))
        mix[-250:] *= np.linspace(1, 0, 250)
        sf.write(ART / 'audio/sfx' / (key+'_0.mp3'), mix, RATE, format='MP3')


def atlas(br, tiny):
    meta = json.loads((br / 'fx/fx.json').read_text())['@128']
    rows = []
    for key in ('build_dust', 'upgrade_sparkle', 'frost_burst', 'base_smoke'):
        v = meta[key]
        rows.append((key, Image.open(br / 'fx' / v['file']), v['frames'], *v['anchor'], v['fps']))
    rows.append(('splash', Image.open(tiny / 'Particle FX/Water Splash.png'), 9, 96, 112, 10))
    clouds = Image.open(tiny / 'Terrain/Decorations/Clouds/Clouds_01.png')
    shade = Image.new('RGBA', clouds.size, (19, 53, 71))
    shade.putalpha(clouds.getchannel('A').filter(ImageFilter.GaussianBlur(16)))
    rows.append(('shade', shade, 1, 288, 128, 1))
    # Leave transparent gutters to avoid sampling adjacent frames when scaled.
    out = Image.new('RGBA', (max(im.width+2*n for _, im, n, *_ in rows),
                            sum(im.height+2 for _, im, *_ in rows)))
    y = 1
    for key, im, n, ax, ay, fps in rows:
        assert im.width % n == 0
        w, h = im.width // n, im.height
        for j in range(n):
            out.paste(im.crop((j*w, 0, (j+1)*w, h)), (1+j*(w+2), y))
        print(f'  {key}: [{y}, {w}, {h}, {n}, {ax}, {ay}, {fps}],')
        y += h+2
    out.save(ART / 'feedback.webp', quality=92, method=6)


if __name__ == '__main__':
    bastion, swords, sounds = map(Path, sys.argv[1:])
    audio(sounds)
    atlas(bastion, swords)
