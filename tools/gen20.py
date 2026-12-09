# wave tables for chapter 1 (20 waves unless a level sets n), written into script.js
import json, re, sys
AFX = ['swift', 'regen', 'shield', 'split']
LV = {
 # gold, n0, nk, armStart, armK, hpScale, specials {kind: (from, base, per)}, bosses {wave: (id, hp mult of normal hp)}
 # n = number of waves (default 20); span = which 20-wave step the last wave matches, so a short level still ramps up
 'c1l1': dict(gold=250, n0=9,  nk=1.15, a0=7, ak=.45, hs=1.00, sp={}, boss={10:('yawn', 12)}, n=10, span=14),
 'c1l2': dict(gold=320, n0=9,  nk=1.25, a0=6, ak=.5,  hs=1.06, sp={}, boss={20:('king', 12)}),
 'c1l3': dict(gold=330, n0=10, nk=1.9, a0=5, ak=.55, hs=1.10, sp={}, boss={20:('gilg', 12)}),
 'c1l4': dict(gold=340, n0=10, nk=1.4,  a0=5, ak=.6,  hs=1.16, sp={'rain':(4, 2, .25), 'hop':(9, 2, .3)}, boss={20:('lucas', 13)}),
 'c1l5': dict(gold=420, n0=11, nk=1.45, a0=4, ak=.6,  hs=1.22, sp={'rain':(3, 2, .2), 'phones':(4, 2, .3), 'hop':(7, 2, .25), 'whale':(10, 1, .12)}, boss={10:('yawn', 8), 20:('pizza', 13)}),
 'c1l6': dict(gold=460, n0=12, nk=1.5,  a0=3, ak=.65, hs=1.30, sp={'rain':(4, 2, .25), 'hop':(6, 2, .25), 'phones':(8, 2, .25), 'whale':(11, 1, .15)}, boss={10:('shiti', 8), 20:('overflow', 12)}),
}
# per-wave enemy HP multipliers. Dec 2026: re-tuned with the difficulty bot (2 seeds averaged) so each level's hardest
# waves are in its last third and level 6 is the chapter's climax; level 4's last waves were then eased by hand
HM = {
 'c1l1': [1.227, 1.266, 1.301, 1.723, 1.886, 1.298, 1.148, 1.415, 1.699, 1.092],
 'c1l2': [3.145, 2.696, 2.022, 1.711, 2.041, 1.865, 1.541, 1.16, 1.25, 1.443, 1.516, 1.5, 1.637, 1.8, 2.067, 2.212, 2.266, 2.529, 2.682, 2.315],
 'c1l3': [1.264, 1.112, 0.933, 0.877, 1.218, 1.911, 2.602, 2.798, 3.354, 3.651, 3.677, 3.854, 4.909, 6.163, 8.325, 9.964, 11.103, 12.015, 12.681, 4.392],
 'c1l4': [1.071, 0.919, 0.749, 0.685, 0.954, 1.604, 1.941, 2.087, 2.57, 3.091, 3.471, 3.841, 4.671, 5.2, 5.8, 6.3, 6.7, 7.0, 7.3, 2.59],
 'c1l5': [1.049, 0.88, 0.773, 0.824, 1.451, 1.75, 1.877, 1.878, 1.911, 1.575, 1.579, 1.698, 1.906, 2.025, 2.396, 2.881, 3.318, 3.583, 3.805, 3.125],
 'c1l6': [0.95, 0.811, 0.683, 0.627, 0.968, 1.365, 1.643, 1.663, 1.728, 1.488, 1.314, 1.301, 1.386, 1.518, 1.927, 2.22, 2.452, 2.437, 2.67, 2.181],
}
BEATS = {'c1l1':{3:6}, 'c1l2':{3:5}, 'c1l3':{3:5}, 'c1l4':{2:4, 3:6, 4:9}, 'c1l5':{2:4, 3:6, 4:10}, 'c1l6':{6:20}}
scale = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
def rows(lid):
    p = LV[lid]; hs = p['hs'] * scale.get(lid, 1); out = []
    nw = p.get('n', 20); span = p.get('span', nw)
    for w in range(1, nw + 1):
        x = 1 + (w - 1) * (span - 1) / max(1, nw - 1)   # position on the 20-wave curve
        n = round(p['n0'] + p['nk'] * (x - 1))
        a = round((x - p['a0'] + 1) * p['ak']) + (1 if x >= p['a0'] else 0) if x >= p['a0'] else 0
        nh = round(2.4 * hs * (1 + .16 * (x - 1) + .009 * (x - 1) ** 2) * HM.get(lid, [1] * nw)[w - 1], 1)
        ah = round(nh * 2.3, 1)
        boss, bh = (None, 0)
        if w in p['boss']: bid, m = p['boss'][w]; boss, bh = bid, round(nh * m * 2.3)
        pool = AFX[:2] if lid == 'c1l1' else AFX[:3] if lid == 'c1l2' else AFX
        xr = round(x)
        aff = [pool[((xr - 8) // 3) % len(pool)]] if xr >= 8 and xr % 3 == 2 and w not in p['boss'] else []
        sp = {k: round(b + per * (w - f)) for k, (f, b, per) in p['sp'].items() if w >= f}
        r = [n, a, nh, ah, boss, bh, aff]
        if sp: r.append(sp)
        out.append(r)
    return out
s = open('script.js').read()
for lid, p in LV.items():
    i = s.index("id:'%s'" % lid); j = s.index('waves:', i); k = s.index('\n', j)
    s = s[:j] + 'waves:' + json.dumps(rows(lid), ensure_ascii=False, separators=(',', ':')).replace('"', "'") + ',' + s[k:]
    s = re.sub(r"(id:'%s'[^\n]*?gold:)\d+" % lid, lambda m: m.group(1) + str(p['gold']), s, count=1)
    if '--beats' in sys.argv:
        bi = s.index('beats:{', i); oi = s.index('outro:', bi); seg = s[bi:oi]
        seg = re.sub(r'(?<=[{\n ])(\d+):\[', lambda m: str(BEATS[lid].get(int(m.group(1)), int(m.group(1)))) + ':[', seg)
        s = s[:bi] + seg + s[oi:]
open('script.js', 'w').write(s)
print('ok')
