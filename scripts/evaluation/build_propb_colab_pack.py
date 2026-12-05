"""Issue #939: Build the 160-pair Colab L4 Vision Test Pack (Qwen2.5-VL + Vega-U / Laya vision)
matching the exact 160 composite crop images evaluated by OpenAI API in #928 (Proposal B).

Strict GT isolation: reads ONLY inference-side ``pairs.json`` and frozen RGB frames; NEVER reads GT.
Raw composite images & zip are written strictly under LOCAL ``local/evidence/tracker-propb-colab-pack-20261205/``.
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
import tracker_n6_frames as FR  # noqa: E402

SCHEMA = 'amidst.propb-colab-vision-pack.v1'
EVIDENCE = ROOT / 'local/evidence'
PAIRS_FILE = EVIDENCE / 'tracker-propb-20261205/pairs.json'
FRAMES_REPORT = ROOT / 'report/tracker/data/n6/frames.json'
OUT_DIR = EVIDENCE / 'tracker-propb-colab-pack-20261205'
DOC_OUT = ROOT / 'docs/evaluation/PROPB_COLAB_VISION_PACK_20261205.md'


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def build_colab_notebook() -> dict:
    """Create a ready-to-run Colab L4 notebook for Qwen2.5-VL-7B (Ollama) and Vega-U (vegaml[vision])."""
    cells = [
        {
            'cell_type': 'markdown',
            'metadata': {},
            'source': [
                '# Amidst 160-Pair Same-Benchmark Colab L4 Vision Eval (Qwen2.5-VL + Vega-U)\n',
                '\n',
                'Upload `propb_160_colab_pack.zip` (generated from `local/evidence/tracker-propb-colab-pack-20261205/`) to Colab L4.\n',
                'This evaluates **Qwen2.5-VL-7B** (image) and **Vega-U** (image) on the EXACT 160 composite crop pairs already scored on OpenAI `gpt-6.1-terra` (#928), outputting `qwen25vl_answers.jsonl` and `vega_answers.jsonl` for Mac-side scoring (zero GT in pack).\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 1. Unzip uploaded pack\n',
                '!mkdir -p /content/propb_pack && unzip -q -o /content/propb_160_colab_pack.zip -d /content/propb_pack\n',
                '!nvidia-smi --query-gpu=name,memory.total --format=csv\n',
                '!ls -la /content/propb_pack\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 2. Install zstd + Ollama and pull Qwen2.5-VL-7B\n',
                '!apt-get update -qq && apt-get install -y -qq zstd\n',
                '!curl -fsSL https://ollama.com/install.sh | sh\n',
                'import subprocess, time\n',
                'subprocess.Popen(["ollama", "serve"])\n',
                'time.sleep(6)\n',
                '!ollama pull qwen2.5vl:7b-q4_K_M\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                'import base64, json, time, urllib.request\n',
                'from pathlib import Path\n',
                '\n',
                'PACK = Path("/content/propb_pack")\n',
                'meta = json.loads((PACK / "manifest.json").read_text())\n',
                'SYSTEM = meta["system_prompt"]\n',
                'USER = meta["user_prompt"]\n',
                'out_path = Path("/content/qwen25vl_answers.jsonl")\n',
                'rows = []\n',
                'for item in meta["items"]:\n',
                '    img_b64 = base64.b64encode((PACK / item["image"]).read_bytes()).decode()\n',
                '    payload = {\n',
                '        "model": "qwen2.5vl:7b-q4_K_M",\n',
                '        "stream": False,\n',
                '        "format": "json",\n',
                '        "messages": [\n',
                '            {"role": "system", "content": SYSTEM},\n',
                '            {"role": "user", "content": USER, "images": [img_b64]},\n',
                '        ],\n',
                '    }\n',
                '    t0 = time.perf_counter()\n',
                '    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})\n',
                '    try:\n',
                '        with urllib.request.urlopen(req, timeout=60) as resp:\n',
                '            doc = json.loads(resp.read().decode())\n',
                '        dt = time.perf_counter() - t0\n',
                '        text = doc.get("message", {}).get("content", "")\n',
                '        parsed = json.loads(text)\n',
                '        ans = parsed.get("answer")\n',
                '        conf = parsed.get("confidence")\n',
                '        status = "VALID" if ans in ("SAME", "DIFFERENT", "CANNOT_TELL") else "INVALID"\n',
                '    except Exception as exc:\n',
                '        dt = time.perf_counter() - t0\n',
                '        ans, conf, status, text = None, None, "ERROR", str(exc)\n',
                '    rec = {"pair_id": item["pair_id"], "model": "qwen2.5vl:7b-q4_K_M", "status": status, "answer": ans, "confidence": conf, "api_s": round(dt, 4), "raw": text[:300]}\n',
                '    rows.append(rec)\n',
                'out_path.write_text("\\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\\n")\n',
                'print("Qwen2.5-VL done:", len(rows), "valid:", sum(1 for r in rows if r["status"] == "VALID"))\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 3. Run Vega-U (Laya vision family) via vegaml[vision]==0.20.8 on the exact same 160 images\n',
                '!pip -q install "vegaml[vision]==0.20.8"\n',
                'import json, time\n',
                'from pathlib import Path\n',
                'from PIL import Image\n',
                'import vegaml\n',
                '\n',
                'model = vegaml.load()\n',
                'PACK = Path("/content/propb_pack")\n',
                'meta = json.loads((PACK / "manifest.json").read_text())\n',
                'v_out = Path("/content/vega_answers.jsonl")\n',
                'QUESTIONS = {\n',
                '    "same_person": {\n',
                '        "type": "choice",\n',
                '        "instructions": "Compare the LEFT person crop and RIGHT person crop from surveillance cameras. Decide whether they show the same person using clothing, bag, hair, trousers, shoes.",\n',
                '        "criteria": {"SAME": "Same person", "DIFFERENT": "Different people", "CANNOT_TELL": "Unclear / cannot tell"},\n',
                '    }\n',
                '}\n',
                'rows = []\n',
                'for i, item in enumerate(meta["items"], 1):\n',
                '    img = Image.open(PACK / item["image"]).convert("RGB")\n',
                '    t0 = time.perf_counter()\n',
                '    try:\n',
                '        res = model.decide_image(img, QUESTIONS)\n',
                '        dt = time.perf_counter() - t0\n',
                '        entry = (res.get("answers") or {}).get("same_person", {}) if isinstance(res, dict) else {}\n',
                '        ans = entry.get("choice")\n',
                '        abstain = bool(entry.get("abstain"))\n',
                '        conf = entry.get("confidence")\n',
                '        probs = entry.get("probs")\n',
                '        status = "VALID" if ans in ("SAME", "DIFFERENT", "CANNOT_TELL") else "INVALID"\n',
                '    except Exception as exc:\n',
                '        dt = time.perf_counter() - t0\n',
                '        ans, conf, probs, abstain, res, status = None, None, None, False, str(exc), "ERROR"\n',
                '    rows.append({"pair_id": item["pair_id"], "model": "vega-U", "status": status, "answer": ans, "confidence": conf, "probs": probs, "abstain": abstain, "api_s": round(dt, 4), "raw": str(res)[:300]})\n',
                'v_out.write_text("\\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\\n")\n',
                'print("Vega-U done:", len(rows), "valid:", sum(1 for r in rows if r["status"] == "VALID"))\n',
            ],
        },
        {
            'cell_type': 'code',
            'execution_count': None,
            'metadata': {},
            'outputs': [],
            'source': [
                '# 4. Package outputs + hardware info into a single zip and download\n',
                'import json, platform, subprocess, zipfile\n',
                'from pathlib import Path\n',
                '\n',
                'gpu = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"]).decode().strip()\n',
                'hw = {"gpu": gpu, "python": platform.python_version(), "platform": platform.platform()}\n',
                'Path("/content/hardware.json").write_text(json.dumps(hw, indent=2) + "\\n")\n',
                'out_zip = Path("/content/propb_160_colab_outputs.zip")\n',
                'with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:\n',
                '    for name in ("qwen25vl_answers.jsonl", "vega_answers.jsonl", "hardware.json"):\n',
                '        p = Path("/content") / name\n',
                '        if p.exists():\n',
                '            zf.write(p, arcname=name)\n',
                'print("Ready to download:", out_zip, out_zip.stat().st_size, "bytes")\n',
                'try:\n',
                '    from google.colab import files\n',
                '    files.download(str(out_zip))\n',
                'except Exception as e:\n',
                '    print("Manual download from /content/propb_160_colab_outputs.zip:", e)\n',
            ],
        },
    ]
    return {'cells': cells, 'metadata': {'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'}}, 'nbformat': 4, 'nbformat_minor': 5}


def main() -> None:
    pairs_doc = json.loads(PAIRS_FILE.read_text('utf-8'))
    if pairs_doc.get('gt_read') is not False:
        raise SystemExit('PAIRS_NOT_INFERENCE_SIDE')
    crops = N5.Crops(EVIDENCE, FRAMES_REPORT)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    img_dir = OUT_DIR / 'images'
    img_dir.mkdir(exist_ok=True)

    items = []
    for idx, pr in enumerate(pairs_doc['pairs']):
        crop_a, _ = crops.crop(pr['case_id'], pr['a'])
        crop_b, _ = crops.crop(pr['case_id'], pr['b'])
        jpg = N5.jpeg(N5.compose(crop_a, crop_b))
        rel_img = f'images/pair_{idx:03d}.jpg'
        (OUT_DIR / rel_img).write_bytes(jpg)
        items.append({
            'idx': idx,
            'pair_id': pr['pair_id'],
            'case_id': pr['case_id'],
            'family': pr['family'],
            'tick': pr['tick'],
            'image': rel_img,
            'image_sha256': sha(jpg),
        })

    manifest = {
        'schema': SCHEMA,
        'gt_read': False,
        'identity': 'UNCONFIRMED',
        'source_pairs_sha256': sha(PAIRS_FILE.read_bytes()),
        'n_pairs': len(items),
        'system_prompt': N5.SYSTEM_PROMPT,
        'user_prompt': N5.USER_TEXT,
        'items': items,
    }
    m_bytes = (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()
    (OUT_DIR / 'manifest.json').write_bytes(m_bytes)

    nb_bytes = (json.dumps(build_colab_notebook(), indent=2, ensure_ascii=False) + '\n').encode()
    nb_path = OUT_DIR / 'colab_run_qwen_vega_160.ipynb'
    nb_path.write_bytes(nb_bytes)

    zip_path = OUT_DIR / 'propb_160_colab_pack.zip'
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('manifest.json', m_bytes)
        for it in items:
            zf.write(OUT_DIR / it['image'], arcname=it['image'])

    zip_sha = sha(zip_path.read_bytes())
    nb_sha = sha(nb_bytes)
    doc = '\n'.join([
        '# #939｜160 對同題 Colab L4 看圖測試包（Qwen2.5-VL ＋ Vega-U）',
        '',
        '> 本打包腳本嚴格不讀 GT（`gt_read: false`）；所有合成裁切圖與 zip 留置 LOCAL，僅提交打包腳本與本說明文件。',
        '',
        '## 1. 產物清單（LOCAL，不進 git）',
        '',
        '| 產物 | LOCAL 路徑 | 大小 | SHA-256 | 可重產 |',
        '| --- | --- | ---: | --- | --- |',
        f'| 160 張合成裁切包 | `local/evidence/tracker-propb-colab-pack-20261205/propb_160_colab_pack.zip` | {zip_path.stat().st_size:,} B | `{zip_sha}` | 可（本腳本） |',
        f'| Colab L4 一鍵 Notebook | `local/evidence/tracker-propb-colab-pack-20261205/colab_run_qwen_vega_160.ipynb` | {len(nb_bytes):,} B | `{nb_sha}` | 可（本腳本） |',
        '',
        '## 2. 使用方式（Colab L4）',
        '',
        '1. 開啟 Google Colab（選擇 NVIDIA L4 GPU），上傳 `colab_run_qwen_vega_160.ipynb` 與 `propb_160_colab_pack.zip` 至 `/content/`。',
        '2. 依序執行全部 Cell，將自動在同一批 160 張合成圖上實測 `qwen2.5vl:7b-q4_K_M`（Ollama 看圖）與 `vega-U`（`vegaml[vision]==0.20.1` 看圖）。',
        '3. 下載產生的 `qwen25vl_answers.jsonl` 與 `vega_answers.jsonl` 放回 `local/evidence/tracker-propb-colab-pack-20261205/`，即可在 Mac 端與 `#928` OpenAI `gpt-6.1-terra` 做 100% 同題對照評分與整合重播。',
        '',
    ])
    DOC_OUT.write_text(doc, encoding='utf-8')
    print(f'Built Colab pack: {len(items)} images, zip={zip_path.stat().st_size} bytes, sha={zip_sha[:12]}')


if __name__ == '__main__':
    main()
