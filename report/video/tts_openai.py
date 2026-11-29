#!/usr/bin/env python3
"""OpenAI text-to-speech for the demo video narration, through ApiGuard (#836). Never calls the API except via ``ApiGuard.run_audio``.

  dry-run (default, no network):   tts_openai.py plan  --model tts-1-hd --text-file a.txt [--text-file b.txt ...]
  one synthesis:                   tts_openai.py speak --model gpt-4o-mini-tts --voice coral --instructions "..." --text-file a.txt --out a.mp3
Server-side guard config comes from the usual AMIDST_API_* environment (ENABLED, MAX_USD_*, PRICES_FILE=configs/agent_eval/audio_price_table_v1.json,
USAGE_DIR). The API key is read from OPENAI_API_KEY and is never printed or logged. Request text is not written to the ledger.
"""
import argparse, json, os, sys, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from amidst.q1q5 import api_budget as ab  # noqa: E402

CALLER = 'video_tts'
URL = 'https://api.openai.com/v1/audio/speech'


def synth(model, voice, text, instructions, fmt):
    body = {'model': model, 'voice': voice, 'input': text, 'response_format': fmt}
    if instructions and model.startswith('gpt-4o'):
        body['instructions'] = instructions
    key = os.environ.get('OPENAI_API_KEY')
    if not key:
        raise SystemExit('OPENAI_API_KEY is not set')
    req = urllib.request.Request(URL, json.dumps(body).encode(), {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'OpenAI TTS HTTP {e.code}') from None   # never echo headers or body


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['plan', 'speak'])
    ap.add_argument('--model', required=True); ap.add_argument('--voice', default='coral'); ap.add_argument('--instructions', default='')
    ap.add_argument('--text-file', action='append', required=True); ap.add_argument('--out'); ap.add_argument('--format', default='mp3')
    a = ap.parse_args(argv)
    cfg = ab.GuardConfig.from_env()
    texts = [Path(f).read_text('utf-8').strip() for f in a.text_file]
    if a.cmd == 'plan':
        chars = sum(len(t) for t in texts) // max(1, len(texts))
        # tts-1* are per character; gpt-4o-mini-tts is priced per estimated audio minute (~4 characters/second of Mandarin speech)
        kw = {'characters_per_call': chars} if 'usd_per_mchar' in (cfg.prices or {}).get(a.model, {}) else {'minutes_per_call': chars / 4 / 60}
        print(json.dumps(ab.estimate_audio_run(model=a.model, calls=len(texts), prices=cfg.prices, config=cfg, **kw), ensure_ascii=False, indent=1))
        return 0
    text = texts[0]
    price = (cfg.prices or {}).get(a.model, {})
    q = {'characters': len(text)} if 'usd_per_mchar' in price else {'minutes': len(text) / 4 / 60}
    res = ab.ApiGuard(cfg).run_audio(CALLER, a.model, fn=lambda: synth(a.model, a.voice, text, a.instructions, a.format), **q)
    if not res.allowed:
        print(json.dumps({'allowed': False, 'reason': res.reason})); return 2
    Path(a.out).write_bytes(res.value)
    print(json.dumps({'allowed': True, 'out': a.out, 'bytes': len(res.value), 'est_cost_usd': round(res.est_cost_usd, 6)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
