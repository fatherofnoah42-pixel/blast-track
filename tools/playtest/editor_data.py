#!/usr/bin/env python3
"""Build the data file for the difficulty-curve editor page from the bot runs, the wave tables and the device values.

    python3 tools/playtest/editor_data.py [runs.json] [out.json]
"""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools')); sys.path.insert(0, str(ROOT / 'tools' / 'playtest'))
import balance_model as bm   # noqa: E402
from difficulty_bot import value_table   # noqa: E402

runs = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'tools/playtest/out/difficulty_runs.json').read_text())
src = (ROOT / 'tools/gen20.py').read_text(encoding='utf-8')
LV = eval(re.search(r'^LV = (\{.*?^\})', src, re.S | re.M).group(1))
m_hm = re.search(r'^HM = (\{.*?^\})', src, re.S | re.M)
HM = eval(m_hm.group(1)) if m_hm else {}
cfg = json.loads((ROOT / 'tools/cfg_default.json').read_text())
G = cfg['global']
script = (ROOT / 'tools/script.js').read_text(encoding='utf-8')
VT = value_table()

def eff(dev):
    k, p = dev.split(':'); p = [int(c) for c in p]; v = VT.get(k)
    if not v: return 0
    e = v['base']
    for i in range(3):
        if p[i] > 0 and v['paths'][i]: e = max(e, v['paths'][i][p[i] - 1])
    return e

levels = []
for lid, p in LV.items():
    m = re.search(r"\{id:'%s'.*?unlock:\[([^\]]*)\]" % lid, script)
    unlock = re.findall(r"'(\w+)'", m.group(1)) if m else []
    lv = {'id': lid, 'unlock': unlock, 'params': {k: p[k] for k in ('gold', 'n0', 'nk', 'a0', 'ak', 'hs')},
          'sp': {k: list(v) for k, v in p['sp'].items()}, 'hm': HM.get(lid, [1] * 20), 'boss': {str(w): list(v) for w, v in p['boss'].items()}, 'modes': {}}
    for mode in ('off', 'heat'):
        rs = [r for r in runs if r['level'] == lid and (r['miner'] == 'heat') == (mode == 'heat') and r['miner'] in (False, 'heat')]
        if not rs: continue
        waves = []
        for w in range(20):
            rr = [r['rows'][w] for r in rs if len(r['rows']) > w]
            if not rr: break
            waves.append({'danger': round(sum(x['danger'] for x in rr) / len(rr), 3),
                          'leaks': round(sum(max(0, x['leaks']) for x in rr) / len(rr), 1),
                          'fire': round(sum(sum(eff(d) for d in x['devices'].split()) for x in rr) / len(rr), 1),
                          'spent': round(sum(x['spentTotal'] for x in rr) / len(rr)),
                          'devices': rr[0]['devices']})
        lv['modes'][mode] = {'runs': len(rs), 'waves': waves, 'minerBuilt': any('miner:' in x['devices'] for r in rs for x in r['rows'])}
    levels.append(lv)

# device audit: per device, base and each path tier: cumulative cost, damage estimate, damage per 100 GST, marginal
rows = bm.table(cfg); devices = []
names = {t['id']: t['name']['zh'] for t in cfg['towers']}
for t in cfg['towers']:
    k = t['id']; d = {'id': k, 'name': names[k], 'cost': t['cost'], 'dmg': t['dmg'], 'rate': t['rate'], 'range': t['range'], 'paths': []}
    base = [r for r in rows if r['tower'] == k and r['path'] == 0][0]; d['eff'] = round(base['eff'], 2)
    pn = {pp['path']: pp for pp in cfg['paths'] if pp['tower'] == k}
    for pi in (1, 2, 3):
        L = sorted([r for r in rows if r['tower'] == k and r['path'] == pi], key=lambda r: r['tier'])
        if not L: continue
        d['paths'].append({'name': pn[pi]['name']['zh'], 'tiers': [{'tier': r['tier'], 'name': r['name'] if isinstance(r['name'], str) else r['name'].get('zh', ''),
            'cost': r['cost'], 'cum': r['cum'], 'eff': round(r['eff'], 2), 'func': r.get('func') or ''} for r in L]})
    devices.append(d)

hpk = {'rain': G['hpRain'], 'hop': G['hpHop'], 'phones': G['hpPhones'], 'whale': G['hpWhale']}
out = {'levels': levels, 'devices': devices, 'hpk': hpk, 'note': 'bot runs: seeds averaged per wave; fire = sum of estimated device damage the bot owned that wave (balance_model units)'}
dst = Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / 'tools/playtest/out/editor_data.json')
dst.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':'))); print('wrote', dst, dst.stat().st_size, 'bytes')

# also refresh the editor page itself (tools/playtest/editor/index.html = page.html + this data)
ed = ROOT / 'tools/playtest/editor'
(ed / 'index.html').write_text((ed / 'page.html').read_text(encoding='utf-8').replace('__DATA__', json.dumps(out, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')), encoding='utf-8')
print('wrote', ed / 'index.html')
