#!/usr/bin/env python3
"""Build art/audio/sfx/*.mp3 from Kenney's CC0 sound packs.

Sources (all CC0 1.0, www.kenney.nl), cloned from these GitHub mirrors:
  Impact Sounds     https://github.com/Boyquotes/kenney-impact-sounds-for-godot
  Interface Sounds  https://github.com/Calinou/kenney-interface-sounds
  RPG Audio         https://github.com/Boyquotes/kenney-rpg-audio-for-godot

    python3 art/audio/make_sfx.py /path/to/folder/with/the/three/clones

Each clip: leading silence trimmed (so it fires on the frame), mono 44.1 kHz, peak-normalised
to -3 dBFS, MP3 96 kb/s (decodes in every browser, iPhone Safari included).
The game picks a random take per play and varies pitch and volume, so 2-5 takes per sound is enough.
"""
import re, subprocess, sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'sfx'
IMPACT, UI, RPG = 'kenney-impact-sounds-for-godot', 'kenney-interface-sounds', 'kenney-rpg-audio-for-godot'
# game sound -> (pack, source file stem pattern, how many takes)
MAP = {
    'canhit':  (IMPACT, 'impact_tin_medium_00{}', 5),    # can lands on a runner
    'crit':    (IMPACT, 'impact_metal_heavy_00{}', 4),   # critical hit
    'kill':    (IMPACT, 'impact_punch_medium_00{}', 5),  # runner knocked down
    'bosskill':(IMPACT, 'impact_punch_heavy_00{}', 3),   # boss knocked down
    'slip':    (IMPACT, 'impact_soft_medium_00{}', 4),   # banana peel slip
    'bowl':    (IMPACT, 'impact_soft_heavy_00{}', 3),    # one peel takes out several runners
    'box':     (IMPACT, 'impact_plank_medium_00{}', 4),  # drone box lands
    'shatter': (IMPACT, 'impact_glass_heavy_00{}', 4),   # ice-shatter combo
    'bell':    (IMPACT, 'impact_bell_heavy_00{}', 3),    # other combos, big moments
    'coin':    (RPG,    ['handle_coins', 'handle_coins_2'], 2),  # coins land on the GST counter
    'click':   (UI,     'click_00{}', 4),                # any button
    'select':  (UI,     'select_00{}', 4),               # open a device panel
    'confirm': (UI,     'confirmation_00{}', 3),         # build / upgrade
    'error':   (UI,     'error_00{}', 2),                # not enough GST
    'drop':    (UI,     'drop_00{}', 4),                 # device placed
}


def find(root, pack, stem):
    for ext in ('.ogg', '.wav'):
        hits = [p for p in (root / pack).rglob(stem + ext)]
        if hits: return hits[0]
    return None


def peak_db(path):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.search(r'max_volume: (-?[\d.]+) dB', r.stderr)
    return float(m.group(1)) if m else 0.0


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    OUT.mkdir(parents=True, exist_ok=True)
    made = 0
    for name, (pack, pat, n) in MAP.items():
        stems = pat if isinstance(pat, list) else [pat.format(i) for i in range(n + 2)]
        k = 0
        for stem in stems:
            if k >= n: break
            src = find(root, pack, stem)
            if not src: continue
            tmp = OUT / f'.{name}.wav'
            subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(src), '-ac', '1', '-ar', '44100',
                            '-af', 'silenceremove=start_periods=1:start_threshold=-45dB', str(tmp)], check=True)
            gain = -3.0 - peak_db(tmp)
            subprocess.run(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-i', str(tmp), '-af', f'volume={gain:.2f}dB',
                            '-codec:a', 'libmp3lame', '-b:a', '96k', str(OUT / f'{name}_{k}.mp3')], check=True)
            tmp.unlink(); k += 1; made += 1
        print(f'{name:9s} {k} takes')
    print('made', made, 'files in', OUT)


if __name__ == '__main__':
    main()
