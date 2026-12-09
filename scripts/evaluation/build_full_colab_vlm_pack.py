"""Issue #941: Build the FULL N5 E (1,403) + K (389) = 1,792-pair Colab L4 Vision Pack
for self-supervised calibrated Vega-U (0.11 s) and Qwen2.5-VL-7B (1.22 s) closed-loop 28-segment evaluation.

Strict GT isolation: reads ONLY frozen inference-side N5 ``pairs.json`` and RGB frames; NEVER reads GT.
Raw images & zip stay strictly under LOCAL ``local/evidence/tracker-open-vlm-full-20261205/``.
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n5_cloud as N5  # noqa: E402

SCHEMA = 'amidst.full-ek-colab-vlm-pack.v1'
EXPECTED_N_E = 1403
EXPECTED_N_K = 389
EXPECTED_N_TOTAL = EXPECTED_N_E + EXPECTED_N_K
EVIDENCE = ROOT / 'local/evidence'
N5_PAIRS = EVIDENCE / 'tracker-n5-cloud-20261201/r1/pairs.json'
FRAMES_REPORT = ROOT / 'report/tracker/data/n6/frames.json'
OUT_DIR = EVIDENCE / 'tracker-open-vlm-full-20261205'
NB_COMMIT = ROOT / 'report/tracker/data/calibrated-open-vlm-vega-u/colab_run_full_vega_qwen.ipynb'


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def validate_pair_counts(pairs: list[dict]) -> tuple[int, int, int]:
    """Fail fast if frozen N5 E/K/total pair counts deviate from 1,403 + 389 = 1,792."""
    n_total = len(pairs)
    n_e = sum(1 for item in pairs if item.get('set') == 'E')
    n_k = sum(1 for item in pairs if item.get('set') == 'K')
    if (n_e, n_k, n_total) != (EXPECTED_N_E, EXPECTED_N_K, EXPECTED_N_TOTAL):
        raise ValueError(
            f'Unexpected N5 pair counts: E={n_e}, K={n_k}, total={n_total} '
            f'(expected E={EXPECTED_N_E}, K={EXPECTED_N_K}, total={EXPECTED_N_TOTAL})'
        )
    return n_e, n_k, n_total


def build_notebook() -> dict:
    cells = [
        {
            'cell_type': 'markdown',
            'metadata': {},
            'source': [
                '# Amidst Full E+K (1,792-Pair) Colab L4 Vision Eval — Vega-U (0.11s) + Qwen2.5-VL-7B (1.22s)\n',
                '\n',
                '1. Select **NVIDIA L4 GPU**.\n',
                '2. Upload `full_ek_colab_pack.zip` to `/content/full_ek_colab_pack.zip`.\n',
                '3. **Run All**: Cell 2 finishes **Vega-U** in ~4 minutes and immediately downloads `vega_full_outputs.zip`! Cell 3 then runs **Qwen2.5-VL-7B** (~35–40 min, resume-safe every 50 images) and downloads `qwen25vl_full_outputs.zip`.\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 1. Verify upload & unzip full E+K pack\n',
                '!ls -lh /content/full_ek_colab_pack.zip\n',
                '!mkdir -p /content/full_ek_pack && unzip -q -o /content/full_ek_colab_pack.zip -d /content/full_ek_pack\n',
                '!nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv\n',
                '!ls -la /content/full_ek_pack\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 2. Run Vega-U 0.8B (~3.5-4 min for all 1,792 pairs) -> immediately zip & download vega_full_outputs.zip\n',
                '!pip -q install "vegaml[vision]==0.20.8"\n',
                'import json, platform, subprocess, time, zipfile\n',
                'from pathlib import Path\n',
                'from PIL import Image\n',
                'import vegaml\n',
                '\n',
                'PACK = Path("/content/full_ek_pack")\n',
                'meta = json.loads((PACK / "manifest.json").read_text())\n',
                'v_out = Path("/content/vega_full_answers.jsonl")\n',
                'done = {}\n',
                'if v_out.exists():\n',
                '    for line in v_out.read_text().splitlines():\n',
                '        if line.strip():\n',
                '            r = json.loads(line)\n',
                '            done[r["pair_id"]] = r\n',
                'print(f"Vega-U resuming from {len(done)}/{len(meta[\'items\'])} pairs", flush=True)\n',
                '\n',
                'model = vegaml.load()\n',
                'QUESTIONS = {\n',
                '    "same_person": {\n',
                '        "type": "choice",\n',
                '        "instructions": "Compare the LEFT person crop and RIGHT person crop from surveillance cameras. Decide whether they show the same person using clothing, bag, hair, trousers, shoes.",\n',
                '        "criteria": {"SAME": "Same person", "DIFFERENT": "Different people", "CANNOT_TELL": "Unclear / cannot tell"},\n',
                '    }\n',
                '}\n',
                'with v_out.open("a", encoding="utf-8") as fh:\n',
                '    for i, item in enumerate(meta["items"], 1):\n',
                '        pid = item["pair_id"]\n',
                '        if pid in done:\n',
                '            continue\n',
                '        img = Image.open(PACK / item["image"]).convert("RGB")\n',
                '        t0 = time.perf_counter()\n',
                '        try:\n',
                '            res = model.decide_image(img, QUESTIONS)\n',
                '            dt = time.perf_counter() - t0\n',
                '            entry = (res.get("answers") or {}).get("same_person", {}) if isinstance(res, dict) else {}\n',
                '            ans = entry.get("choice")\n',
                '            abstain = bool(entry.get("abstain"))\n',
                '            conf = entry.get("confidence")\n',
                '            probs = entry.get("probs")\n',
                '            status = "VALID" if isinstance(probs, dict) and "SAME" in probs else "INVALID"\n',
                '        except Exception as exc:\n',
                '            dt = time.perf_counter() - t0\n',
                '            ans, conf, probs, abstain, status = None, None, None, False, f"ERROR:{type(exc).__name__}"\n',
                '        rec = {"pair_id": pid, "set": item["set"], "model": "vega-U", "status": status, "answer": ans, "confidence": conf, "probs": probs, "abstain": abstain, "api_s": round(dt, 4)}\n',
                '        fh.write(json.dumps(rec, ensure_ascii=False) + "\\n")\n',
                '        done[pid] = rec\n',
                '        if i % 100 == 0 or i == 1 or i == len(meta["items"]):\n',
                '            fh.flush()\n',
                '            print(f"[Vega-U {i}/{len(meta[\'items\'])}] last={status} ans={ans} {dt:.3f}s", flush=True)\n',
                '\n',
                'gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"]).decode().strip()\n',
                'hw = {"gpu": gpu, "python": platform.python_version(), "platform": platform.platform()}\n',
                'Path("/content/hardware.json").write_text(json.dumps(hw, indent=2) + "\\n")\n',
                'v_zip = Path("/content/vega_full_outputs.zip")\n',
                'with zipfile.ZipFile(v_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:\n',
                '    zf.write(v_out, arcname="vega_full_answers.jsonl")\n',
                '    zf.write("/content/hardware.json", arcname="hardware.json")\n',
                'print("Vega-U DONE! Downloading:", v_zip, v_zip.stat().st_size, "bytes", flush=True)\n',
                'try:\n',
                '    from google.colab import files\n',
                '    files.download(str(v_zip))\n',
                'except Exception as e:\n',
                '    print("Manual download /content/vega_full_outputs.zip:", e)\n',
                'del model\n',
                'import gc, torch; gc.collect(); torch.cuda.empty_cache()\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 3. Install zstd + Ollama + Qwen2.5-VL-7B and run all 1,792 pairs (~35-40 min, resume-safe every 50)\n',
                '!apt-get update -qq && apt-get install -y -qq zstd\n',
                '!curl -fsSL https://ollama.com/install.sh | sh\n',
                'import base64, json, subprocess, time, urllib.request, zipfile\n',
                'from pathlib import Path\n',
                'subprocess.Popen(["ollama", "serve"])\n',
                'time.sleep(6)\n',
                '!ollama pull qwen2.5vl:7b-q4_K_M\n',
                '\n',
                'PACK = Path("/content/full_ek_pack")\n',
                'meta = json.loads((PACK / "manifest.json").read_text())\n',
                'SYSTEM, USER = meta["system_prompt"], meta["user_prompt"]\n',
                'q_out = Path("/content/qwen25vl_full_answers.jsonl")\n',
                'done = {}\n',
                'if q_out.exists():\n',
                '    for line in q_out.read_text().splitlines():\n',
                '        if line.strip():\n',
                '            r = json.loads(line)\n',
                '            if r.get("status") == "VALID":\n',
                '                done[r["pair_id"]] = r\n',
                'print(f"Qwen2.5-VL resuming from {len(done)}/{len(meta[\'items\'])} valid pairs", flush=True)\n',
                '\n',
                '# Warmup call on image 0 (not recorded) so model is resident in L4 VRAM\n',
                'warm_b64 = base64.b64encode((PACK / meta["items"][0]["image"]).read_bytes()).decode()\n',
                'warm_req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps({"model": "qwen2.5vl:7b-q4_K_M", "stream": False, "format": "json", "options": {"num_ctx": 2048, "num_predict": 40, "temperature": 0}, "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER, "images": [warm_b64]}]}).encode(), headers={"Content-Type": "application/json"})\n',
                'try:\n',
                '    with urllib.request.urlopen(warm_req, timeout=120) as resp: resp.read()\n',
                '    print("Warmup complete!", flush=True)\n',
                'except Exception as e:\n',
                '    print("Warmup warning:", e, flush=True)\n',
                '\n',
                'with q_out.open("a", encoding="utf-8") as fh:\n',
                '    for i, item in enumerate(meta["items"], 1):\n',
                '        pid = item["pair_id"]\n',
                '        if pid in done:\n',
                '            continue\n',
                '        img_b64 = base64.b64encode((PACK / item["image"]).read_bytes()).decode()\n',
                '        payload = {"model": "qwen2.5vl:7b-q4_K_M", "stream": False, "format": "json", "options": {"num_ctx": 2048, "num_predict": 80, "temperature": 0}, "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": USER, "images": [img_b64]}]}\n',
                '        t0 = time.perf_counter()\n',
                '        req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})\n',
                '        try:\n',
                '            with urllib.request.urlopen(req, timeout=60) as resp:\n',
                '                doc = json.loads(resp.read().decode())\n',
                '            dt = time.perf_counter() - t0\n',
                '            text = doc.get("message", {}).get("content", "")\n',
                '            parsed = json.loads(text)\n',
                '            ans, conf = parsed.get("answer"), parsed.get("confidence")\n',
                '            status = "VALID" if ans in ("SAME", "DIFFERENT", "CANNOT_TELL") else "INVALID"\n',
                '        except Exception as exc:\n',
                '            dt = time.perf_counter() - t0\n',
                '            ans, conf, status, text = None, None, "ERROR", str(exc)\n',
                '        rec = {"pair_id": pid, "set": item["set"], "model": "qwen2.5vl:7b-q4_K_M", "status": status, "answer": ans, "confidence": conf, "api_s": round(dt, 4), "raw": text[:200]}\n',
                '        fh.write(json.dumps(rec, ensure_ascii=False) + "\\n")\n',
                '        done[pid] = rec\n',
                '        if i % 50 == 0 or i == 1 or i == len(meta["items"]):\n',
                '            fh.flush()\n',
                '            print(f"[Qwen2.5-VL {i}/{len(meta[\'items\'])}] last={status} {ans} {dt:.2f}s", flush=True)\n',
                '\n',
                'q_zip = Path("/content/qwen25vl_full_outputs.zip")\n',
                'with zipfile.ZipFile(q_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:\n',
                '    zf.write(q_out, arcname="qwen25vl_full_answers.jsonl")\n',
                '    if Path("/content/hardware.json").exists():\n',
                '        zf.write("/content/hardware.json", arcname="hardware.json")\n',
                'print("Qwen2.5-VL DONE! Downloading:", q_zip, q_zip.stat().st_size, "bytes", flush=True)\n',
                'try:\n',
                '    from google.colab import files\n',
                '    files.download(str(q_zip))\n',
                'except Exception as e:\n',
                '    print("Manual download /content/qwen25vl_full_outputs.zip:", e)\n',
            ],
        },
    ]
    return {'cells': cells, 'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}}, 'nbformat': 4, 'nbformat_minor': 5}


def main() -> None:
    pairs_doc = json.loads(N5_PAIRS.read_text('utf-8'))
    if pairs_doc.get('gt_read') is not False:
        raise SystemExit('N5_PAIRS_NOT_INFERENCE_SIDE')
    validate_pair_counts(pairs_doc['pairs'])
    crops = N5.Crops(EVIDENCE, FRAMES_REPORT)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img_dir = OUT_DIR / 'images'
    img_dir.mkdir(exist_ok=True)

    items = []
    for idx, pr in enumerate(pairs_doc['pairs']):
        crop_a, _ = crops.crop(pr['case_id'], pr['a'])
        crop_b, _ = crops.crop(pr['case_id'], pr['b'])
        jpg = N5.jpeg(N5.compose(crop_a, crop_b))
        rel_img = f'images/pair_{idx:04d}.jpg'
        (OUT_DIR / rel_img).write_bytes(jpg)
        items.append({
            'idx': idx,
            'pair_id': pr['pair_id'],
            'set': pr['set'],
            'kind': pr.get('kind'),
            'case_id': pr['case_id'],
            'family': pr['family'],
            'tick': pr['tick'],
            'image': rel_img,
            'image_sha256': sha(jpg),
        })

    n_e, n_k, n_total = validate_pair_counts(items)
    manifest = {
        'schema': SCHEMA,
        'gt_read': False,
        'identity': 'UNCONFIRMED',
        'n5_pairs_sha256': sha(N5_PAIRS.read_bytes()),
        'n_total': n_total,
        'n_E': n_e,
        'n_K': n_k,
        'system_prompt': N5.SYSTEM_PROMPT,
        'user_prompt': N5.USER_TEXT,
        'items': items,
    }
    m_bytes = (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()
    (OUT_DIR / 'manifest.json').write_bytes(m_bytes)

    nb_bytes = (json.dumps(build_notebook(), indent=2, ensure_ascii=False) + '\n').encode()
    (OUT_DIR / 'colab_run_full_vega_qwen.ipynb').write_bytes(nb_bytes)
    NB_COMMIT.parent.mkdir(parents=True, exist_ok=True)
    NB_COMMIT.write_bytes(nb_bytes)

    zip_path = OUT_DIR / 'full_ek_colab_pack.zip'
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('manifest.json', m_bytes)
        for it in items:
            zf.write(OUT_DIR / it['image'], arcname=it['image'])

    print(f"Built FULL E+K pack: total={len(items)} (E={manifest['n_E']}, K={manifest['n_K']}), "
          f"zip={zip_path.stat().st_size:,} B, sha={sha(zip_path.read_bytes())[:12]}")


if __name__ == '__main__':
    main()
