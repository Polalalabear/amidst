#!/usr/bin/env python3
"""Narration track + subtitles from narration.json.  Usage: build_audio.py <workdir> [--tts say]
Interim TTS = macOS `say` (zh_TW). Each cue is fitted into its [start,end] slot with ffmpeg atempo (<= 1.3x; warns above).
Outputs: <workdir>/narration.m4a (180 s, mixed to the cue start times), <workdir>/subs.srt, <workdir>/cue_report.json"""
import json, re, subprocess, sys, pathlib
FF = '/Users/polalabear/amidst/.venv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1'
work = pathlib.Path(sys.argv[1]); work.mkdir(parents=True, exist_ok=True)
data = json.load(open(pathlib.Path(__file__).with_name('narration.json'), encoding='utf8'))
def dur(p):
    r = subprocess.run([FF, '-hide_banner', '-i', str(p)], capture_output=True, text=True).stderr
    m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', r); return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
def ts(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60; return f'{h:02d}:{m:02d}:{s:06.3f}'.replace('.', ',')
report, inputs, filt, srt, n = [], [], [], [], 1
for i, c in enumerate(data['cues']):
    raw = work / f"{c['id']}.aiff"; fit = work / f"{c['id']}.wav"
    subprocess.run(['say', '-v', data['voice'], '-o', str(raw), c['text']], check=True)
    d = dur(raw); slot = c['end'] - c['start']; tempo = max(1.0, d / slot * 1.01)
    subprocess.run([FF, '-y', '-loglevel', 'error', '-i', str(raw), '-af', f'atempo={tempo:.4f},aresample=44100', '-ac', '1', str(fit)], check=True)
    real = dur(fit); report.append({'id': c['id'], 'start': c['start'], 'slot': round(slot, 2), 'raw': round(d, 2), 'tempo': round(tempo, 3), 'final': round(real, 2), 'WARN': tempo > 1.3})
    inputs += ['-i', str(fit)]; filt.append(f"[{i}:a]adelay={int(c['start']*1000)}:all=1[a{i}]")
    # subtitle chunks: split on punctuation, time proportional to characters
    parts = [p for p in re.split(r'(?<=[，。？；：、！])', c['text']) if p.strip()]
    tot = sum(len(p) for p in parts); t = c['start']
    for p in parts:
        seg = real * len(p) / tot; srt.append(f"{n}\n{ts(t)} --> {ts(t + seg - 0.05)}\n{p.strip('，。；：、')}\n"); n += 1; t += seg
mix = ''.join(f'[a{i}]' for i in range(len(data['cues']))) + f"amix=inputs={len(data['cues'])}:normalize=0,apad=whole_dur=180,atrim=0:180[o]"
subprocess.run([FF, '-y', '-loglevel', 'error', *inputs, '-filter_complex', ';'.join(filt) + ';' + mix, '-map', '[o]', '-c:a', 'aac', '-b:a', '192k', str(work / 'narration.m4a')], check=True)
(work / 'subs.srt').write_text('\n'.join(srt), encoding='utf8'); json.dump(report, open(work / 'cue_report.json', 'w'), indent=1)
for r in report: print(r)
