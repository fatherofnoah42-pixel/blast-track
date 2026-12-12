import json, re
exec(open('trans.py').read())
cfg = json.load(open('cfg_default.json'))
for k in ['globalDesc', 'bossParams']: cfg.pop(k, None)
for c in cfg['cards']: c.pop('note', None)
for a in cfg.get('art', []): [a.pop(k, None) for k in ('kind', 'desc', 'prio')]
s = open('script.js').read()
s = re.sub(r'const DEFAULT_CFG = .*?;\n', lambda m: 'const DEFAULT_CFG = ' + json.dumps(cfg, ensure_ascii=False) + ';\n', s, count=1, flags=re.S)
en = {k: v[0] for k, v in T.items()}; fr = {k: v[1] for k, v in T.items()}
s = re.sub(r'const I18N = .*?;\n', lambda m: 'const I18N = ' + json.dumps({'zh': {}, 'en': en, 'fr': fr}, ensure_ascii=False) + ';\n', s, count=1, flags=re.S)

import base64, os
if os.path.exists('map_park.jpg'):
    uri = 'data:image/jpeg;base64,' + base64.b64encode(open('map_park.jpg', 'rb').read()).decode()
    s = re.sub(r"const PARK_IMG = '.*?';\n", lambda m: "const PARK_IMG = '" + uri + "';\n", s, count=1, flags=re.S)
# maps made in the map editor: ../maps/<id>.json (+ optional painted background ../maps/<id>.jpg|png|webp)
import glob
MD = os.path.join('..', 'maps')
fm, bg = {}, {}
for f in sorted(glob.glob(os.path.join(MD, '*.json'))):
    mid = os.path.splitext(os.path.basename(f))[0]
    fm[mid] = json.load(open(f, encoding='utf-8'))
    # The online game reads the whole package on entering a level. Bundle
    # geometry + grid as an offline fallback, without duplicating large images.
    if 'game' in fm[mid]:
        fm[mid]['game'].pop('image', None)
        continue
    for ext, mime in (('jpg', 'jpeg'), ('jpeg', 'jpeg'), ('png', 'png'), ('webp', 'webp')):
        im = os.path.join(MD, mid + '.' + ext)
        if os.path.exists(im): bg[mid] = f'data:image/{mime};base64,' + base64.b64encode(open(im, 'rb').read()).decode(); break
# scenery masks made by tools/map_blocks.py: ../maps/<id>.blocks.png, 1 px per 10 map px, black = no building
blocks = {}
try:
    from PIL import Image
    for f in sorted(glob.glob(os.path.join(MD, '*.blocks.png'))):
        im = Image.open(f).convert('1')
        blocks[os.path.basename(f)[:-len('.blocks.png')]] = {'w': im.width, 'h': im.height, 'cell': 10, 'bits': base64.b64encode(im.tobytes()).decode()}
except ImportError:
    raise SystemExit('Install Pillow to embed scenery masks before rebuilding')
s = re.sub(r'const MAP_BLOCKS = .*?;\n', lambda m: 'const MAP_BLOCKS = ' + json.dumps(blocks) + ';\n', s, count=1, flags=re.S)
s = re.sub(r'const FORGE_MAPS = .*?;\n', lambda m: 'const FORGE_MAPS = ' + json.dumps(fm, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c') + ';\n', s, count=1, flags=re.S)
s = re.sub(r'const FORGE_BG = .*?;\n', lambda m: 'const FORGE_BG = ' + json.dumps(bg) + ';\n', s, count=1, flags=re.S)
print('editor maps:', ', '.join(f"{k}{' + bg' if k in bg else ''}" for k in fm) or 'none', '| scenery masks:', ', '.join(blocks) or 'none')
open('script.js', 'w').write(s)
# coverage check: every tr()/tf() literal must have en+fr
keys = set(re.findall(r"\btr\('([^']+)'\)", s)) | set(re.findall(r"\btf\('([^']+)'", s))
h = open('head.html').read(); keys |= set(re.findall(r'data-i18n(?:-aria)?="([^"]+)"', h))
miss = [k for k in keys if re.search(r'[一-鿿]', k) and k not in T]
print('missing translations:', miss)
