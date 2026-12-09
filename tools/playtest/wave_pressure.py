#!/usr/bin/env python3
"""Wave-pressure check for chapter 1, using the tower-defense skill's curve model.

Reads the live level, enemy and can data out of the built game (headless Chromium), writes one
td_curve_check spec per level into tools/playtest/specs/, and, if the checker script is given,
runs it on every spec and prints a table.

    python3 tools/playtest/wave_pressure.py
    python3 tools/playtest/wave_pressure.py --checker /path/to/awesome-gamedev-agent-skills/skills/genres/tower-defense/scripts/td_curve_check.py

The checker (Apache-2.0) lives in https://github.com/gamedev-skills/awesome-gamedev-agent-skills.
Its model buys one reference tower with all gold before each wave and compares
  pressure = DPS the wave needs / (DPS owned x efficiency).
Aim for 0.6-0.95 with breathers; above 1.0 is a wall, long runs below 0.6 are trivial.
It ignores upgrades' utility, combos, cards, splash and slows, so read it as a curve check, not a verdict.
Two reference towers are checked: a plain can, and the best-value upgraded can (1-1-0).
"""
import argparse, functools, http.server, json, socketserver, subprocess, sys, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPECS = Path(__file__).resolve().parent / 'specs'

DUMP = """(() => {
  const B = __bd, S = B.S, G = B.G; S.gold = 1e9;
  const route = B.ROUTES[0], sp = B.buildSpots(2);
  const near = sp.filter(([x, y]) => route.pts.some(([a, b]) => Math.hypot(a - x, b - y) < 62));
  // average stretch of path one can covers, over 12 placements next to the track
  let zone = 0, n = 0;
  for (let i = 0; i < 12; i++) {
    const s = near[(i * 17 + 3) % near.length], R = B.TOW.dart ? 95 : 95, pts = route.pts;
    let inR = 0;
    for (let j = 1; j < pts.length; j++) { const [a, b] = pts[j - 1], [c, d] = pts[j], seg = Math.hypot(c - a, d - b), m = Math.ceil(seg / 2);
      for (let k = 0; k < m; k++) { const x = a + (c - a) * (k + .5) / m, y = b + (d - b) * (k + .5) / m; if (Math.hypot(x - s[0], y - s[1]) <= R) inR += seg / m; } }
    zone += inR; n++;
  }
  const PC = B.PATHS.dart.map(P => P.tiers.map(x => x[1]));
  let refN = 0; const ref = p => { const s = near[(refN++ * 29 + 40) % near.length]; B.buildTower('dart', s[0], s[1], p); const t = S.towers.at(-1), st = t.s;
    const crit = Math.min(1, G.critBase + (st.crit || 0)), cm = st.critMul || G.critMul;
    return {cost: B.TOW.dart.cost + p.reduce((a, l, i) => a + PC[i].slice(0, l).reduce((x, y) => x + y, 0), 0), dps: st.dmg * (st.multi || 1) / st.rate * (1 + crit * (cm - 1))}; };
  const E = {}; for (const [k, e] of Object.entries(B.E)) E[k] = {spd: e.spd, gold: e.gold};
  return {zone: zone / n, plain: ref([0, 0, 0]), upgraded: ref([1, 1, 0]), E,
    G: {waveReward: G.waveReward, spawnBase: G.spawnBase, spawnPerWave: G.spawnPerWave, spawnMin: G.spawnMin, spawnArmorMult: G.spawnArmorMult,
        hp: {rain: G.hpRain, hop: G.hpHop, phones: G.hpPhones, whale: G.hpWhale}},
    levels: B.CH1.map(l => ({id: l.id, gold: l.gold, waves: l.waves}))};
})()"""


def dump():
    from playwright.sync_api import sync_playwright
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.goto(f'http://127.0.0.1:{srv.server_address[1]}/index.html?r=canvas')
        pg.wait_for_function('window.__bd && __bd.S'); pg.wait_for_timeout(400)
        pg.evaluate('__bd.newGame(__bd.CH1[1].id, {quick:true})')
        pg.wait_for_function('["ready", "between"].includes(__bd.S.state)')
        d = pg.evaluate(DUMP); b.close()
    srv.shutdown()
    return d


def spec_for(level, d, ref):
    G, E, waves = d['G'], d['E'], []
    for w, row in enumerate(level['waves'], 1):
        n, a, nh, ah, boss, bh, aff = row[:7]
        extra = row[7] if len(row) > 7 else {}
        gap = max(G['spawnMin'], G['spawnBase'] - w * G['spawnPerWave'])
        groups = [dict(hp=nh, count=n, speed=E['norm']['spd'], spacing=gap, bounty=E['norm']['gold'])]
        for k, c in extra.items():
            mult = G['hp'].get(k, 1)
            groups.append(dict(hp=nh * mult, count=c, speed=E[k]['spd'], spacing=gap * (G['spawnArmorMult'] if k == 'whale' else 1), bounty=E[k]['gold']))
        if a: groups.append(dict(hp=ah, count=a, speed=E['arm']['spd'], spacing=gap * G['spawnArmorMult'], bounty=E['arm']['gold']))
        if boss: groups.append(dict(hp=bh, count=1, speed=E['boss']['spd'], spacing=gap, bounty=E['boss']['gold']))
        waves.append(dict(groups=groups, clear_bonus=G['waveReward']))
    return dict(start_gold=level['gold'], tower=dict(cost=round(ref['cost']), dps=round(ref['dps'], 3)), kill_zone=round(d['zone'], 1), efficiency=0.6, waves=waves)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--checker', help='path to td_curve_check.py from the tower-defense skill')
    args = ap.parse_args()
    d = dump(); SPECS.mkdir(exist_ok=True)
    print(f"kill zone per can ≈ {d['zone']:.0f} px of path; plain can {d['plain']['cost']} GST / {d['plain']['dps']:.2f} DPS; "
          f"can 1-1-0 {d['upgraded']['cost']} GST / {d['upgraded']['dps']:.2f} DPS")
    rows = []
    for lv in d['levels']:
        for tag in ('plain', 'upgraded'):
            path = SPECS / f"{lv['id']}_{tag}.json"
            path.write_text(json.dumps(spec_for(lv, d, d[tag]), indent=1))
            if args.checker:
                r = subprocess.run([sys.executable, '-I', args.checker, str(path), '--json'], capture_output=True, text=True)
                try: res = json.loads(r.stdout)
                except Exception: print(r.stdout, r.stderr); continue
                rows.append((lv['id'], tag, res))
    if not args.checker:
        print('specs written to', SPECS); return
    # The model puts every tower on one shared stretch of track; here cans are spread along a long path, so its absolute
    # numbers run high. Calibrate each curve so wave 1 sits at 0.6 (the skill's "first wave teaches") and read the shape.
    print('curve shape, calibrated so wave 1 = 0.60 (breathers = waves easier than the one before):')
    for lid, tag, res in rows:
        pr = [w.get('pressure') for w in res.get('waves', res.get('rows', []))]
        if not pr or not pr[0]: continue
        k = 0.6 / pr[0]; c = [p * k for p in pr]
        br = sum(1 for i in range(1, len(c)) if c[i] < c[i - 1] * 0.97)
        q = lambda f: c[min(len(c) - 1, round(f * (len(c) - 1)))]   # quarter points, so 10-wave levels read like 20-wave ones
        print(f"{lid} {tag:8s} {len(c)} waves: 1/4={q(.25):.2f} 1/2={q(.5):.2f} 3/4={q(.75):.2f} last={c[-1]:.2f}  x{c[-1] / c[0]:.1f} from w1, breathers={br}")
        print('    ' + ' '.join(f'{p:.2f}' for p in c))


if __name__ == '__main__':
    main()
