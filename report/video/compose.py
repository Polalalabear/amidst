#!/usr/bin/env python3
"""Compose the 3:00 video: concat segment clips, burn subtitles, mux narration.
Usage: compose.py <scene12.mp4> <workbench.mp4> <live_sim.mp4> <scene34.mp4> <audio_dir> <out.mp4> [font]
Each clip must be 1920x1080/30fps; durations 25/75/40/40 s."""
import subprocess, sys, pathlib
FF = '/Users/polalabear/amidst/.venv/lib/python3.12/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1'
s12, wb, live, s34, adir, out = sys.argv[1:7]; font = sys.argv[7] if len(sys.argv) > 7 else 'Heiti TC'
adir = pathlib.Path(adir)
style = f"FontName={font},FontSize=11,Bold=1,PrimaryColour=&H00FFFFFF&,OutlineColour=&HE0101010&,BackColour=&H80000000&,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=5"
fc = ("[1:v]scale=1805:1015:flags=lanczos,pad=1920:1080:57:0:color=0x0B0F19,setsar=1[w];[0:v]setsar=1[a];[2:v]setsar=1[c];[3:v]setsar=1[d];[a][w][c][d]concat=n=4:v=1:a=0[v];"
      f"[v]subtitles={adir}/subs.srt:force_style='{style}',format=yuv420p[vo]")
subprocess.run([FF, '-y', '-loglevel', 'error', '-i', s12, '-i', wb, '-i', live, '-i', s34, '-i', str(adir / 'narration.m4a'),
  '-filter_complex', fc, '-map', '[vo]', '-map', '4:a', '-t', '180', '-r', '30', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium',
  '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '44100', '-movflags', '+faststart', out], check=True)
print('wrote', out)
