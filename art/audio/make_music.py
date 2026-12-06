#!/usr/bin/env python3
"""Turn four generated tracks (e.g. from ACE-Step) into seamless game music loops.

    python3 art/audio/make_music.py between.wav wave.wav boss.wav frenzy.wav [--bpm 126] [--bars 16]

Order: between waves, normal wave, boss wave, frenzy. Any format ffmpeg reads works.
For each track it:
  1. finds the real tempo near --bpm (AI tracks drift a little), the beat grid and the downbeat;
  2. tries every --bars long section that starts on a downbeat and keeps the one whose ending flows back into its
     start most smoothly (compares the sound just after the section with the sound at its start), avoiding quiet
     intros and outros;
  3. crossfades the seam (the first 30 ms blend in the sound that followed the section), normalises loudness to
     about -20 LUFS with peaks under -1 dBTP, and writes the loop twice in a row as MP3;
  4. writes art/audio/music/stems.json; the game plays the second copy in a loop (so MP3 start padding can't
     leave a gap) and switches between tracks on bar lines.
Needs numpy and ffmpeg.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent / 'music'
NAMES = ['between', 'wave', 'boss', 'frenzy']
SR, SR_A, HOP = 44100, 22050, 512


def decode(path, sr, ch):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', str(ch), '-ar', str(sr), '-'], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)
    return a.reshape(-1, ch) if ch > 1 else a


def stft_mag(x):
    n = 2048; win = np.hanning(n).astype(np.float32)
    frames = 1 + (len(x) - n) // HOP
    idx = np.arange(n)[None, :] + HOP * np.arange(frames)[:, None]
    return np.abs(np.fft.rfft(x[idx] * win, axis=1)).astype(np.float32)


def analyse(mono, bpm_hint):
    M = stft_mag(mono); L = np.log1p(10 * M)
    flux = np.maximum(0, np.diff(L, axis=0)).sum(1); flux = np.concatenate([[0], flux])
    env = flux - np.convolve(flux, np.ones(16) / 16, 'same'); env = np.maximum(env, 0)
    fps = SR_A / HOP
    # tempo: autocorrelation over 100-160 BPM with a prior around the hint
    ac = np.correlate(env, env, 'full')[len(env) - 1:]
    best, bpm = -1, bpm_hint
    for b in np.arange(100, 160.01, 0.05):
        lag = 60 * fps / b
        i0 = int(lag); fr = lag - i0
        if i0 + 1 >= len(ac): continue
        v = (ac[i0] * (1 - fr) + ac[i0 + 1] * fr) * np.exp(-0.5 * ((b - bpm_hint) / 6) ** 2)
        if v > best: best, bpm = v, b
    P = 60 * fps / bpm   # frames per beat
    # beat phase: the offset whose beat positions collect the most onset energy
    ph = np.arange(0, P, 0.25)
    nb = int((len(env) - P) / P)
    score = [env[np.clip((p + P * np.arange(nb)).astype(int), 0, len(env) - 1)].sum() for p in ph]
    p0 = ph[int(np.argmax(score))]
    # refine: snap each predicted beat to the nearest onset peak (sub-frame, parabolic), then fit one straight line
    # through all of them; the slope is the true beat period (the coarse search is only good to ~0.5 BPM)
    # fit over a growing window (12, 24, 48 ... beats) so drift from the coarse guess never exceeds a quarter beat
    nb_all = int((len(env) - p0) / P)
    for _pass, span in enumerate([12, 24, 48, 96, 192, 100000]):
      k_idx, t_idx = [], []
      nb = min(nb_all, span)
      for k in range(nb):
          c = p0 + P * k; wdw = P / 4; lo, hi = int(max(1, c - wdw)), int(min(len(env) - 2, c + wdw))
          if hi <= lo: continue
          i = lo + int(np.argmax(env[lo:hi + 1]))
          if env[i] <= np.median(env) * 1.5: continue
          y0, y1, y2 = env[i - 1], env[i], env[i + 1]; d = (y0 - y2) / (2 * (y0 - 2 * y1 + y2) + 1e-12)
          k_idx.append(k); t_idx.append(i + float(np.clip(d, -.5, .5)))
      if len(k_idx) > 8:
          k_idx, t_idx = np.array(k_idx, float), np.array(t_idx)
          for _ in range(3):   # drop outliers (fills, syncopation) and refit
              b, a0 = np.polyfit(k_idx, t_idx, 1); r = np.abs(t_idx - (a0 + b * k_idx)); keep = r < max(1.0, 2.5 * np.median(r))
              k_idx, t_idx = k_idx[keep], t_idx[keep]
          b, a0 = np.polyfit(k_idx, t_idx, 1); P, p0 = b, a0
          bpm = 60 * fps / P
    # absolute phase at sample level: STFT frames lag the attack, so snap each grid beat to the steepest rise of the
    # waveform's 5 ms energy envelope within a quarter beat, and shift the whole grid by the median offset
    beat_s = P * HOP / SR_A
    t_grid = p0 * HOP / SR_A + beat_s * np.arange(int((len(mono) / SR_A - p0 * HOP / SR_A) / beat_s))
    w = int(0.005 * SR_A); e5 = np.sqrt(np.convolve(mono.astype(np.float64) ** 2, np.ones(w) / w, 'same')); de = np.diff(e5, prepend=e5[0])
    offs = []
    for tb in t_grid:
        lo, hi = int((tb - beat_s / 4) * SR_A), int((tb + beat_s / 4) * SR_A)
        if lo < 1 or hi >= len(de): continue
        seg = de[lo:hi]
        if seg.max() <= 0: continue
        offs.append((lo + int(np.argmax(seg))) / SR_A - tb)
    if offs: t_grid = t_grid + float(np.median(offs))
    t_grid = t_grid[t_grid >= 0]
    # downbeat: of the 4 beat offsets, the one whose beats carry the most bass (< 150 Hz) in the next 120 ms
    lp = np.convolve(mono.astype(np.float64), np.ones(int(SR_A / 300)) / int(SR_A / 300), 'same') ** 2
    def bass_at(ts): return sum(lp[int(t * SR_A):int((t + .12) * SR_A)].sum() for t in ts if (t + .12) * SR_A < len(lp))
    # half-beat check: hi-hats on the off-beat can pull the grid half a beat out; the beat is where the bass is
    half = t_grid + beat_s / 2
    if bass_at(half) > 1.2 * bass_at(t_grid): t_grid = half
    db = int(np.argmax([bass_at(t_grid[j::4]) for j in range(4)]))
    return bpm, t_grid[db::4], M   # bar starts in seconds


def pick_loop(bars_t, M, bars, bar_len):
    fps = SR_A / HOP
    rms = np.sqrt((M ** 2).mean(1)); med = np.median(rms)
    best = None
    for i in range(1, len(bars_t) - bars - 1):
        s, e = bars_t[i], bars_t[i] + bars * bar_len
        fs, fe, w = int(s * fps), int(e * fps), int(0.35 * fps)
        if fe + w >= len(M): break
        a, b = np.log1p(M[fs:fs + w]), np.log1p(M[fe:fe + w])
        seam = float(np.mean((a - b) ** 2))
        lvl = float(np.mean(rms[fs:fe])) / (med + 1e-9)
        cost = seam + (3.0 * (0.85 - lvl) if lvl < 0.85 else 0)   # avoid quiet intros/outros
        if best is None or cost < best[0]: best = (cost, s, e, seam, lvl)
    return best


def loudness(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)
    return float(m[-1]) if m else -20.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tracks', nargs='+'); ap.add_argument('--bpm', type=float, default=126); ap.add_argument('--bars', type=int, default=16)
    ap.add_argument('--lufs', type=float, default=-20)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {'bpm': a.bpm, 'volume': 0.7, 'files': {}, 'loops': {}}
    for name, path in zip(NAMES, a.tracks):
        mono = decode(path, SR_A, 1); st = decode(path, SR, 2)
        bpm, bars_t, M = analyse(mono, a.bpm)
        bar_len = 240 / bpm
        bars = a.bars
        while bars > 4 and len(bars_t) < bars + 3: bars //= 2
        got = pick_loop(bars_t, M, bars, bar_len)
        if not got: print(f'{name}: track too short for a {bars}-bar loop', file=sys.stderr); continue
        _, s, e, seam, lvl = got
        i0, i1, f = int(round(s * SR)), int(round(e * SR)), int(0.03 * SR)
        R = st[i0:i1].copy()
        X = st[i1:i1 + f]
        if len(X) == f:   # blend the continuation into the loop start so the wrap-around is seamless
            k = np.linspace(0, 1, f, dtype=np.float32)[:, None]
            R[:f] = R[:f] * k + X * (1 - k)
        tmp = OUT / f'.{name}.wav'; out = OUT / f'{name}.mp3'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', str(tmp)], input=np.concatenate([R, R]).astype(np.float32).tobytes(), check=True)
        g = a.lufs - loudness(tmp)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp), '-af', f'volume={g:.2f}dB,alimiter=limit=0.89:level=false', '-codec:a', 'libmp3lame', '-b:a', '160k', str(out)], check=True)
        tmp.unlink()
        Lr = len(R) / SR
        meta['files'][name] = out.name; meta['loops'][name] = [round(Lr, 6), round(2 * Lr, 6), bars]
        print(f'{name:8s} {Path(path).name}: tempo {bpm:.2f} BPM, loop {s:.2f}-{e:.2f}s ({bars} bars, {Lr:.2f}s), seam {seam:.3f}, level {lvl:.2f}, gain {g:+.1f} dB')
    (OUT / 'stems.json').write_text(json.dumps(meta, indent=1))
    print('wrote', OUT / 'stems.json')


if __name__ == '__main__':
    main()
