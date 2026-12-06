#!/usr/bin/env python3
"""Automated playtest for Blast Track (headless Chromium via Playwright).

Plays real waves of a chapter-1 level with a fixed defence, then writes a report:
frame rate and per-part frame cost, effect counts, console errors, wave progress,
a click-through check, feel checks (hit-stop / shake recovery), screenshots and a GIF.

Usage (from the repo root):
    python3 tools/playtest/play.py                      # desktop + phone, WebGL + Canvas, 4 waves
    python3 tools/playtest/play.py --only desk-webgl --waves 2 --gif
    python3 tools/playtest/play.py --out /tmp/pt --level 2

Needs: pip install playwright pillow   (and a Chromium that Playwright can launch)
Nothing here changes the game; it only drives it through the window.__bd test hook.
"""
import argparse, functools, http.server, json, os, socketserver, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCENARIOS = {
    'desk-webgl':   dict(vw=1280, vh=800, dpr=1, mobile=False, r='webgl'),
    'desk-canvas':  dict(vw=1280, vh=800, dpr=1, mobile=False, r='canvas'),
    'phone-webgl':  dict(vw=390, vh=844, dpr=2, mobile=True, r='webgl'),
    'phone-canvas': dict(vw=390, vh=844, dpr=2, mobile=True, r='canvas'),
}

# A defence that a player could build in chapter 1: cans on two paths, peels, one drone.
DEFENCE = [('dart', [0, 2, 2]), ('dart', [2, 2, 0]), ('dart', [0, 0, 0]), ('bomb', [2, 0, 0]), ('bomb', [0, 0, 0]), ('sniper', [0, 0, 0])]


def serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    handler = functools.partial(Quiet, directory=str(root))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def build_defence(pg):
    return pg.evaluate("""(def) => {
      const B = __bd, S = B.S; S.gold = 99999; S.lives = Math.max(S.lives, 999);
      S.unlocked = Array.from(new Set([...(S.unlocked || []), ...def.map(d => d[0])]));
      const route = B.ROUTES[0].pts, spots = B.buildSpots(2);
      const near = spots.filter(([x, y]) => route.some(([a, b]) => Math.hypot(a - x, b - y) < 62));
      let n = 0;
      def.forEach(([k, p], i) => { const s = near[(i * 11 + 5) % near.length]; try { B.buildTower(k, s[0], s[1], p); n++; } catch (e) {} });
      return n;
    }""", DEFENCE)


def feel_checks(pg):
    """game-feel skill checks: overlapping hit-stops end, local jolts expire, the camera never moves."""
    return pg.evaluate("""async () => {
      const B = __bd, S = B.S, out = {};
      if (!B.feedback) return {skipped: 'no feedback() in this build'};
      B.feedback('large', B.W / 2, B.H / 2); await new Promise(r => setTimeout(r, 30)); B.feedback('large', B.W / 2, B.H / 2);
      const t0 = performance.now();
      while (S.hitstop > 0 && performance.now() - t0 < 1000) await new Promise(r => setTimeout(r, 10));
      out.hitstopEndsMs = Math.round(performance.now() - t0); out.hitstopOk = S.hitstop <= 0 && out.hitstopEndsMs < 400;
      const t1 = performance.now();
      out.joltsMade = (B.S.jolts || []).length;
      while ((B.S.jolts || []).length && performance.now() - t1 < 3000) await new Promise(r => setTimeout(r, 20));
      out.joltsGoneMs = Math.round(performance.now() - t1); out.joltsOk = !(B.S.jolts || []).length;
      out.noCameraShake = !('trauma' in B.S);   // the old full-screen shake kept its state in S.trauma
      return out;
    }""")


def run(sc_name, sc, args, port, outdir, browser):
    from PIL import Image
    rep = dict(scenario=sc_name, errors=[], fps=[], fx_peak=0, shots=[])
    ctx = browser.new_context(viewport={'width': sc['vw'], 'height': sc['vh']}, device_scale_factor=sc['dpr'],
                              is_mobile=sc['mobile'], has_touch=sc['mobile'])
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: rep['errors'].append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and rep['errors'].append(m.text))
    pg.goto(f'http://127.0.0.1:{port}/index.html?r={sc["r"]}&fps=1&pt={int(time.time())}')
    pg.wait_for_function('window.__bd && __bd.S', timeout=20000)
    pg.wait_for_timeout(1200)
    rep['renderer'] = pg.evaluate('__bd.FX.on ? "webgl" : "canvas (" + __bd.FX.why + ")"')
    pg.evaluate(f'__bd.newGame(__bd.CH1[{args.level}].id, {{quick:true}})')
    pg.wait_for_function('["ready", "between"].includes(__bd.S.state)', timeout=20000)

    # click-through: a real click/tap on free ground must reach the game canvas and open the build slot
    spot = pg.evaluate('__bd.buildSpots(2)[40]')
    r = pg.evaluate('(() => { const r = document.getElementById("cv").getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()')
    W, H = pg.evaluate('[__bd.W, __bd.H]')
    cx, cy = r[0] + spot[0] / W * r[2], r[1] + spot[1] / H * r[3]
    (pg.touchscreen.tap if sc['mobile'] else pg.mouse.click)(cx, cy)
    pg.wait_for_timeout(250)
    rep['click_through'] = pg.evaluate('__bd.S.sel !== null')
    pg.evaluate('__bd.S.sel = null')

    rep['towers'] = build_defence(pg)
    start_wave = pg.evaluate('__bd.S.wave')
    gif_frames, last_shot = [], 0
    t_end = time.time() + args.waves * 45
    while time.time() < t_end:
        st = pg.evaluate('__bd.S.state')
        if st in ('ready', 'between'):
            if pg.evaluate('__bd.S.wave') - start_wave >= args.waves: break
            pg.keyboard.press('Space')
        elif st == 'over':
            break
        elif st != 'wave':
            # mystery box -> pick the first card -> pick the first route; skip story lines
            pg.evaluate('(() => { const b = document.querySelector("#ov [data-skip], #ov [data-card], #ov [data-route], #ov [data-skipstory]"); if (b) b.click(); })()')
        txt = pg.evaluate('document.querySelector(".fpsbox")?.textContent || ""')
        if txt and 'fps' in txt and st == 'wave': rep['fps'].append(txt)
        rep['fx_peak'] = max(rep['fx_peak'], pg.evaluate('__bd.FX.on && __bd.FX.count ? __bd.FX.count().particles : 0'))
        if args.gif and st == 'wave' and len(gif_frames) < 50:
            p = outdir / f'{sc_name}_g{len(gif_frames):02d}.png'; pg.screenshot(path=str(p)); gif_frames.append(p)
        if st == 'wave' and time.time() - last_shot > 8 and len(rep['shots']) < 3:
            p = outdir / f'{sc_name}_{len(rep["shots"])}.png'; pg.screenshot(path=str(p)); rep['shots'].append(p.name); last_shot = time.time()
        pg.wait_for_timeout(120 if args.gif else 250)
    rep['waves_played'] = pg.evaluate('__bd.S.wave') - start_wave
    rep['state_end'] = pg.evaluate('__bd.S.state')
    rep['kills'] = pg.evaluate('__bd.S.kills ?? null')
    rep['feel'] = feel_checks(pg)
    if gif_frames:
        ims = [Image.open(p).convert('RGB') for p in gif_frames]
        w = 480 if sc['vw'] > 600 else 300
        ims = [im.resize((w, round(im.height * w / im.width))) for im in ims]
        ims[0].save(outdir / f'{sc_name}.gif', save_all=True, append_images=ims[1:], duration=120, loop=0)
        for p in gif_frames: p.unlink()
        rep['gif'] = f'{sc_name}.gif'
    # fps summary from the last readouts: "WebGL · 60 fps · worst 17 ms ... \n logic 0.3 · 2D 0.9 · GL 0.2 · UI 0.1 ms"
    import re
    f = [int(m.group(1)) for t in rep['fps'] for m in [re.search(r'(\d+) fps', t)] if m]
    rep['fps_median'] = sorted(f)[len(f) // 2] if f else None
    rep['fps_min'] = min(f) if f else None
    rep['fps_last'] = rep['fps'][-1] if rep['fps'] else None
    rep['fps'] = rep['fps'][-6:]
    ctx.close()
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='', help='comma list of scenarios: ' + ', '.join(SCENARIOS))
    ap.add_argument('--waves', type=int, default=4)
    ap.add_argument('--level', type=int, default=1, help='index into CH1 (1 = City Park level 2)')
    ap.add_argument('--gif', action='store_true')
    ap.add_argument('--out', default=str(ROOT / 'tools' / 'playtest' / 'out'))
    args = ap.parse_args()
    outdir = Path(args.out); outdir.mkdir(parents=True, exist_ok=True)
    names = [s for s in args.only.split(',') if s] or list(SCENARIOS)
    from playwright.sync_api import sync_playwright
    srv, port = serve(ROOT)
    reports = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for n in names:
            t = time.time(); rep = run(n, SCENARIOS[n], args, port, outdir, browser); rep['seconds'] = round(time.time() - t)
            reports.append(rep)
            ok = not rep['errors'] and rep['click_through'] and rep['waves_played'] >= 1
            print(f"{'PASS' if ok else 'FAIL'} {n:13s} renderer={rep['renderer']:8s} waves={rep['waves_played']} fps median={rep['fps_median']} min={rep['fps_min']} "
                  f"fx_peak={rep['fx_peak']} click={rep['click_through']} feel={rep['feel']} errors={len(rep['errors'])}")
            for e in rep['errors'][:5]: print('   error:', e[:200])
        browser.close()
    srv.shutdown()
    (outdir / 'report.json').write_text(json.dumps(reports, ensure_ascii=False, indent=1))
    print('report:', outdir / 'report.json')
    return 0 if all(not r['errors'] and r['click_through'] for r in reports) else 1


if __name__ == '__main__':
    sys.exit(main())
