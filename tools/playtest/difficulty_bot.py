#!/usr/bin/env python3
"""Measure how hard each chapter-1 level really is, wave by wave, by letting a fixed bot play it.

    python3 tools/playtest/difficulty_bot.py                 # all 6 levels, with and without the miner
    python3 tools/playtest/difficulty_bot.py --levels c1l1,c1l2 --out /tmp/runs.json

The bot plays the real game logic (no rendering: it steps the simulation through window.__bd.simStep):
  - between waves it spends all its GST on whatever gives the most estimated damage per GST, using the device value
    table from tools/balance_model.py and looking ahead to later tiers that add damage (so it doesn't stall on
    utility tiers); the game's randomness is seeded, so a run with the same seed and rules replays exactly; placements go to the free spots that cover the most track;
  - it takes the first card in every draft and route choice;
  - "miner" runs build one miner as soon as it is unlocked and they own two damage devices, then treat it like any
    other device; "no miner" runs never build one.
  - it mixes devices: each copy of a kind beyond two is valued 20% lower, so it doesn't build only one kind;
  - modes: off = never builds a miner; on = one miner for blocks only; heat = the miner counts as a damage device
    (its 散热 path) like any other.
Per wave it records: danger (how far along the track the furthest runner got, 0-1; 1 = reached the finish), lives
lost, GST before shopping, GST spent so far, devices owned, blocks mined (each one opens an extra card draft) and
cards held. Lives are set very high so every
run plays all 20 waves. It is one fixed strategy, not a human: read the curves for shape and for differences
between levels and settings, not as exact difficulty.
"""
import argparse, functools, http.server, json, socketserver, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import balance_model as bm   # noqa: E402

BOT = r"""
async ([levelId, useMiner, VT, maxWaves, smart, seed]) => {
  { let a = seed >>> 0; Math.random = () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const PRI = ['twin', 'glass', 'drill', 'cheap', 'overclock', 'bank', 'loot', 'crit', 'freeup', 'coupon', 'breaker', 'heart', 'pop', 'chain', 'maniac', 'golden'];
  const B = __bd, sleep = ms => new Promise(r => setTimeout(r, ms));
  window.__simHold = false; B.newGame(levelId, {quick: true}); await sleep(50);
  window.__simHold = true;
  const S = () => B.S;
  const step = sec => { for (let i = 0, n = Math.round(sec * 30); i < n; i++) B.simStep(1 / 30); };
  const clickOv = () => {
    let sel = '#ov [data-skip], #ov [data-card="0"], #ov [data-route="0"], #ov [data-skipstory], #ov [data-story], #ov [data-kdone]';
    const off = B.S.offer, cards = document.querySelectorAll('#ov [data-card]');
    if (smart && off && cards.length) { let bi = 0, bs = 99; off.forEach((c, i) => { const r = PRI.indexOf(c.id); const sc = r < 0 ? 50 : r; if (sc < bs) { bs = sc; bi = i; } }); sel = `#ov [data-card="${bi}"]`; }
    const b = document.querySelector(sel) || document.querySelector('#ov [data-card], #ov button'); if (b) { b.click(); return true; } return false; };
  for (let i = 0; i < 600 && !['ready', 'between'].includes(S().state); i++) { if (!clickOv()) step(.25); await sleep(2); }
  S().lives = 1e6;
  const routePts = [];
  for (const R of B.ROUTES) for (let i = 1; i < R.pts.length; i++) { const [a, b] = R.pts[i - 1], [c, d] = R.pts[i], L = Math.hypot(c - a, d - b);
    for (let u = 0; u < L; u += 6) routePts.push([a + (c - a) * u / L, b + (d - b) * u / L]); }
  const cov = (x, y, R) => routePts.reduce((n, [a, b]) => n + (Math.hypot(a - x, b - y) <= R ? 1 : 0), 0);
  const effOf = (k, p) => { const v = VT[k]; if (!v) return 0; let e = v.base; for (let i = 0; i < 3; i++) if (p[i] > 0 && v.paths[i]) e = Math.max(e, v.paths[i][p[i] - 1]); return e; };
  // a real player mixes devices (spring-shoe runners jump over banana peels, endurance runners shrug off cans): each
  // extra copy of a kind beyond two is worth 20% less to the bot
  const mixK = k => DMG.filter(d => (S().unlocked || []).includes(d)).length < 2 ? 1 : 0.8 ** Math.max(0, S().towers.filter(t => t.kind === k).length - 2);
  const DMG = ['dart', 'bomb', 'tesla', 'frost', 'sniper', 'truck'].concat(useMiner === 'heat' ? ['miner'] : []);
  // value of buying a device = best damage per GST over buying it plus its first two tiers on any path
  const buildV = (k, c) => { const v = VT[k]; let b = v.base / c; for (let i = 0; i < 3; i++) { let sum = c; for (let j = 0; j < 2 && v.paths[i] && j < v.paths[i].length; j++) { sum += v.costs[i][j]; b = Math.max(b, v.paths[i][j] / sum); } } return b; };
  const shop = () => {
    let guard = 0;
    while (guard++ < 200) {
      const st = S(), opts = [];
      const unlocked = st.unlocked || [];
      const nMin = st.towers.filter(t => t.kind === 'miner').length, nDmg = st.towers.length - nMin;
      if (useMiner === true && unlocked.includes('miner') && nMin < (smart ? 2 : 1) && nDmg >= 2 * (nMin + 1)) {
        const c = B.cost('miner'); if (st.gold >= c) opts.push({v: 1e9, c, act: 'build', k: 'miner'});
      }
      if (smart && useMiner) for (const t of st.towers) if (t.kind === 'miner' && t.p[0] < 3 && nDmg >= 3) { const c = B.upCost(t, 0); if (st.gold >= c) opts.push({v: 1e8, c, act: 'up', t, i: 0}); }
      for (const k of DMG) if (unlocked.includes(k) && VT[k]) { const c = B.cost(k); if (st.gold >= c) opts.push({v: buildV(k, c) * mixK(k), c, act: 'build', k}); }
      for (const t of st.towers) {
        if (t.kind === 'miner' && useMiner !== 'heat') continue;
        for (let i = 0; i < 3; i++) {
          let cap; try { cap = B.pathCap(t, i).cap; } catch (e) { continue; }
          if (t.p[i] >= cap) continue;
          const c = B.upCost(t, i); if (st.gold < c) continue;
          // look ahead: best damage gain per GST over reaching any later tier on this path
          const now = effOf(t.kind, t.p), v = VT[t.kind]; if (!v || !v.paths[i]) continue;
          let best = 0, sum = 0;
          for (let k = t.p[i]; k < Math.min(cap, v.paths[i].length); k++) {
            sum += k === t.p[i] ? c : (v.costs[i][k] || 0) * (st.costMult || 1);
            const p2 = t.p.slice(); p2[i] = k + 1; best = Math.max(best, (effOf(t.kind, p2) - now) / sum);
          }
          if (best > 0) opts.push({v: best, c, act: 'up', t, i});
        }
      }
      if (!opts.length) break;
      opts.sort((a, b) => b.v - a.v); const o = opts[0];
      if (o.act === 'build') {
        const R = B.TOW[o.k].range || 90, sp = B.buildSpots(B.sizeOf(o.k)).map(([x, y]) => [x, y, cov(x, y, R)]).sort((a, b) => b[2] - a[2]);
        if (!sp.length) { VT[o.k] = null; continue; }
        const t = B.buildTower(o.k, sp[0][0], sp[0][1]); if (!t) { VT[o.k] = null; continue; }
        st.gold -= o.c; t.spent = o.c;
      } else {
        const t = o.t; st.gold -= o.c; t.spent += o.c; if (st.coupons > 0) st.coupons--;
        if (t.p[o.i] === 5) for (let j = 0; j < 3; j++) if (j !== o.i) t.p[j] = 0;
        t.p[o.i]++; t.s = B.computeStats(t);
      }
    }
  };
  const rows = [];
  for (let w = 0; w < maxWaves; w++) {
    const st = S();
    if (st.state === 'over' || st.state === 'win') break;
    const goldBefore = Math.round(st.gold), blocks0 = st.blocksWon || 0, lives0 = st.lives, wave0 = st.wave;
    shop();
    B.startWave();
    for (let k = 0; k < 40 && S().state !== 'wave' && S().wave === wave0; k++) { if (!clickOv()) step(.25); await sleep(1); if (['ready', 'between'].includes(S().state)) B.startWave(); }
    let danger = 0, t = 0, maxAlive = 0;
    while (t < 600) {
      const s2 = S();
      if (s2.state === 'wave') { step(.5); t += .5;
        for (const e of s2.enemies) { if (e.dead) continue; e.__L = Math.max(e.__L || 0, e.left || 0); if (e.__L > 0) danger = Math.max(danger, 1 - e.left / e.__L); }
        maxAlive = Math.max(maxAlive, s2.enemies.filter(e => !e.dead).length);
      } else if (['between', 'ready', 'over', 'win'].includes(s2.state)) break;
      else { if (!clickOv()) step(.25); await sleep(1); }
      if ((t * 2) % 40 === 0) await sleep(0);
    }
    const s3 = S();
    rows.push({wave: s3.wave, danger: +danger.toFixed(3), leaks: Math.round(lives0 - s3.lives), goldBefore, spentTotal: s3.towers.reduce((a, x) => a + (x.spent || 0), 0),
      devices: s3.towers.map(x => x.kind + ':' + x.p.join('')).join(' '), blocks: (s3.blocksWon || 0) - blocks0, cards: s3.picked ? s3.picked.size : 0, seconds: t, maxAlive});
    for (let i = 0; i < 300 && !['between', 'ready', 'over', 'win'].includes(S().state); i++) { if (!clickOv()) step(.25); await sleep(1); }
  }
  window.__simHold = false;
  return rows;
}
"""


def value_table():
    cfg = json.loads((ROOT / 'tools' / 'cfg_default.json').read_text())
    rows = bm.table(cfg); VT = {}
    paths = {}
    for p in cfg['paths']: paths.setdefault(p['tower'], {})[p['path']] = p
    for t in cfg['towers']:
        k = t['id']; base = [r for r in rows if r['tower'] == k and r['path'] == 0][0]
        VT[k] = {'base': base['eff'], 'paths': [], 'costs': []}
        for pi in (1, 2, 3):
            L = sorted([r for r in rows if r['tower'] == k and r['path'] == pi], key=lambda r: r['tier'])
            VT[k]['paths'].append([r['eff'] for r in L]); VT[k]['costs'].append([r['cost'] for r in L])
    return VT


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--levels', default='')
    ap.add_argument('--waves', type=int, default=20)
    ap.add_argument('--modes', default='off,on', help="comma list of miner modes: off, on (one miner for blocks), heat (miner used as a heat-damage device)")
    ap.add_argument('--seeds', default='1', help='comma list of random seeds; each level/mode is played once per seed')
    ap.add_argument('--smart', action='store_true', help='pick cards by a priority list and run two miners with hash upgrades')
    ap.add_argument('--out', default=str(ROOT / 'tools' / 'playtest' / 'out' / 'difficulty_runs.json'))
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), functools.partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start(); port = srv.server_address[1]
    VT = value_table(); runs = []
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 900, 'height': 600})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(f'http://127.0.0.1:{port}/index.html?r=canvas'); pg.wait_for_function('window.__bd && __bd.S'); pg.wait_for_timeout(800)
        levels = [x for x in a.levels.split(',') if x] or pg.evaluate('__bd.CH1.map(l => l.id)')
        for lid in levels:
            for miner in [{'off': False, 'on': True, 'heat': 'heat'}[m] for m in a.modes.split(',')]:
              for seed in [int(x) for x in a.seeds.split(',')]:
                t0 = time.time()
                rows = pg.evaluate(BOT, [lid, miner, json.loads(json.dumps(VT)), a.waves, a.smart, seed])
                runs.append({'level': lid, 'miner': miner, 'smart': a.smart, 'seed': seed, 'rows': rows})
                d = [r['danger'] for r in rows]; lk = sum(r['leaks'] for r in rows)
                built_miner = any('miner:' in r['devices'] for r in rows)
                print(f"seed {seed} ", end='')
                print(f"{lid} {('heat' if miner == 'heat' else 'miner' if miner else 'no-miner'):8s} waves {len(rows)} leaks {lk:4d} danger w1 {d[0] if d else '-'} max {max(d) if d else '-'} "
                      f"mean {sum(d) / len(d) if d else 0:.2f} miner built {built_miner} ({time.time() - t0:.0f}s) errors {len(errs)}", flush=True)
        b.close()
    srv.shutdown()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(json.dumps(runs, ensure_ascii=False, indent=1))
    print('wrote', a.out); [print('  error:', e[:200]) for e in errs[:5]]


if __name__ == '__main__':
    main()
