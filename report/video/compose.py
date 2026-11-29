#!/usr/bin/env python3
"""Compose the 3:00 video: concat segment clips, burn subtitles, mux narration.
Usage: compose.py <intro.mp4> <scene12.mp4> <workbench.mp4> <liveA.mp4> <liveB.mp4> <scene34.mp4> <audio_dir> <out.mp4>
Clips: intro 3 s, scene12 25 s, workbench 75 s (shrunk to leave a subtitle strip), LIVE 37 s: either a recorded A|B pair (side by side, 960x1080 each) or one finished 1920x1080 clip with liveB='-', scene34 40 s."""
import subprocess, sys, pathlib
FF = '/Users/polalabear/amidst/.venv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1'
intro, s12, wb, la, lb, s34, adir, out = sys.argv[1:9]; font = 'Heiti TC'
adir = pathlib.Path(adir)
style = f"FontName={font},FontSize=11,Bold=1,PrimaryColour=&H00FFFFFF&,OutlineColour=&HE0101010&,BackColour=&H80000000&,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=5"
fc = ("[2:v]scale=1805:1015:flags=lanczos,pad=1920:1080:57:0:color=0x141413,setsar=1[w];"
      + ("[3:v]setsar=1[l];" if lb == '-' else "[3:v][4:v]hstack=inputs=2,scale=1920:1080,setsar=1[l];") +
      "[0:v]setsar=1[i];[1:v]setsar=1[a];[5:v]setsar=1[d];"
      "[i][a][w][l][d]concat=n=5:v=1:a=0[v];"
      f"[v]subtitles={adir}/subs.srt:force_style='{style}',format=yuv420p[vo]")
subprocess.run([FF, '-y', '-loglevel', 'error', '-i', intro, '-i', s12, '-i', wb, '-i', la, '-i', (la if lb == '-' else lb), '-i', s34, '-i', str(adir / 'narration.m4a'),
  '-filter_complex', fc, '-map', '[vo]', '-map', '6:a', '-t', '180', '-r', '30', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium',
  '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out], check=True)
print('wrote', out)
