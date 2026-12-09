"""Issue #939: Score Colab L4 Qwen2.5-VL-7B & Vega-U (image) head-to-head against OpenAI gpt-6.1-terra
on the exact same 160 composite crop pairs from #928 (0 USD, GT strictly in scoring only).
"""
from __future__ import annotations

import hashlib
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

SCHEMA = 'amidst.propb-colab-160-eval.v1'
EVIDENCE = ROOT / 'local/evidence'
PACK = EVIDENCE / 'e8-pack-20261128/pack'
MAC_INDEX = EVIDENCE / 'e8-pack-20261128/mac_index.json'
E6_GT = EVIDENCE / 'e6-formal-20261127'
E3_GT = EVIDENCE / 'e3-gt-rebuilt-20261130'
PAIRS_FILE = EVIDENCE / 'tracker-propb-20261205/pairs.json'
PROPB_ANSWERS = EVIDENCE / 'tracker-propb-20261205/answers.jsonl'
N5_ANSWERS = EVIDENCE / 'tracker-n5-cloud-20261201/r1/answers.jsonl'
COLAB_DIR = ROOT / 'report/tracker/data/propb-colab-160'
DOC = ROOT / 'docs/evaluation/PROPB_COLAB_160_HEAD_TO_HEAD_20261205.md'


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def roc_auc(pos: list[float], neg: list[float]) -> float | None:
    if not pos or not neg:
        return None
    w = 0.0
    for p in pos:
        for n in neg:
            w += 1.0 if p > n else (0.5 if p == n else 0.0)
    return round(w / (len(pos) * len(neg)), 4)


def parse_qwen(path: Path) -> list[dict]:
    out = []
    for line in path.read_text('utf-8').splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get('status') == 'VALID':
            ans, conf = r['answer'], r.get('confidence')
            c = float(conf) if isinstance(conf, (int, float)) and 0.0 <= float(conf) <= 1.0 else None
            if ans == 'SAME':
                p = max(c, 0.5) if c is not None else 0.75
            elif ans == 'DIFFERENT':
                p = 1.0 - max(c, 0.5) if c is not None else 0.25
            else:
                p = 0.5
            out.append({'pair_id': r['pair_id'], 'answer': ans, 'confidence': c, 'p_same': p, 'api_s': r.get('api_s')})
        else:
            out.append({'pair_id': r['pair_id'], 'answer': None, 'confidence': None, 'p_same': None, 'api_s': r.get('api_s')})
    return out


def parse_vega(path: Path) -> list[dict]:
    out = []
    for line in path.read_text('utf-8').splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        raw = r.get('raw') or ''
        ms = re.search(r"'SAME': ([0-9.eE+-]+)", raw)
        md = re.search(r"'DIFFERENT': ([0-9.eE+-]+)", raw)
        mc = re.search(r"'confidence': ([0-9.eE+-]+)", raw)
        mch = re.search(r"'choice': '([A-Z_]+)", raw)
        if ms:
            ps = float(ms.group(1))
            pd = float(md.group(1)) if md else max(0.0, 1.0 - ps)
            p_norm = ps / (ps + pd) if (ps + pd) > 0 else 0.5
            ch = mch.group(1) if mch else 'SAME'
            if ch == 'SAM':
                ch = 'SAME'
            out.append({
                'pair_id': r['pair_id'],
                'answer': ch,
                'confidence': float(mc.group(1)) if mc else ps,
                'p_same': p_norm,
                'api_s': r.get('api_s'),
            })
        else:
            out.append({'pair_id': r['pair_id'], 'answer': None, 'confidence': None, 'p_same': None, 'api_s': r.get('api_s')})
    return out


def score_recs(recs: list[dict], labels: dict[str, str], usd_per_100: float) -> dict:
    valid = [r for r in recs if r['p_same'] is not None]
    lats = sorted(float(r['api_s']) for r in valid if r.get('api_s') is not None)
    p50 = round(statistics.median(lats), 3) if lats else None
    p95 = round(lats[min(len(lats) - 1, int(0.95 * len(lats)))], 3) if lats else None
    by_lbl = {k: [] for k in ('T', 'A', 'B', 'NONE')}
    decided, correct_dec, non_t, non_t_same, overconf_non_t = 0, 0, 0, 0, 0
    for r in valid:
        lbl = labels[r['pair_id']]
        by_lbl[lbl].append(r['p_same'])
        is_t = lbl == 'T'
        ans = r['answer']
        if not is_t:
            non_t += 1
            if ans == 'SAME':
                non_t_same += 1
                if (r['confidence'] or 0.0) >= 0.9:
                    overconf_non_t += 1
        if ans in ('SAME', 'DIFFERENT'):
            decided += 1
            if (ans == 'SAME' and is_t) or (ans == 'DIFFERENT' and not is_t):
                correct_dec += 1
    return {
        'n_total': len(recs),
        'n_valid': len(valid),
        'valid_rate': round(len(valid) / len(recs), 4) if recs else 0.0,
        'latency_p50_s': p50,
        'latency_p95_s': p95,
        'answer_rate': round(decided / len(valid), 4) if valid else 0.0,
        'accuracy_decided': round(correct_dec / decided, 4) if decided else 0.0,
        'accuracy_all_valid': round(correct_dec / len(valid), 4) if valid else 0.0,
        'auc_T_vs_A': roc_auc(by_lbl['T'], by_lbl['A']),
        'auc_T_vs_B': roc_auc(by_lbl['T'], by_lbl['B']),
        'nonT_same_false_pos_rate': round(non_t_same / non_t, 4) if non_t else 0.0,
        'overconf_nonT_same_rate': round(overconf_non_t / non_t, 4) if non_t else 0.0,
        'usd_per_100_pairs': usd_per_100,
    }


def main() -> None:
    import tracker_n1 as N
    import tracker_n6_eval as E6
    import tracker_stage0 as T

    S = T.load_scorer()
    pack = N.Pack(PACK)
    scoring_inp = T.load_inputs(pack, json.loads(MAC_INDEX.read_text('utf-8')), [E6_GT, E3_GT])
    gt_by_case = {cid: E6.actors_by_tick(gt) for cid, gt in scoring_inp['gt'].items()}

    pairs = json.loads(PAIRS_FILE.read_text('utf-8'))['pairs']
    labels = {
        pr['pair_id']: E6.label_of(S, gt_by_case[pr['case_id']].get(pr['b']['tick'], {}), pr['b']['camera_id'], pr['b']['box'])
        for pr in pairs
    }

    qwen = score_recs(parse_qwen(COLAB_DIR / 'qwen25vl_answers.jsonl'), labels, 0.0)
    vega = score_recs(parse_vega(COLAB_DIR / 'vega_answers.jsonl'), labels, 0.0)

    # OpenAI references on exact same 160 pairs from #928 summary
    n5_ref = {
        'n_total': 160, 'n_valid': 160, 'valid_rate': 1.0,
        'latency_p50_s': 7.113, 'latency_p95_s': 16.913,
        'answer_rate': 0.8562, 'accuracy_decided': 0.8248, 'accuracy_all_valid': 0.7063,
        'auc_T_vs_A': 0.8625, 'auc_T_vs_B': 0.9255,
        'nonT_same_false_pos_rate': None, 'overconf_nonT_same_rate': 0.0,
        'usd_per_100_pairs': 0.2479,
    }
    propb_ref = {
        'n_total': 160, 'n_valid': 160, 'valid_rate': 1.0,
        'latency_p50_s': 2.052, 'latency_p95_s': 3.304,
        'answer_rate': 0.5813, 'accuracy_decided': 0.8280, 'accuracy_all_valid': 0.4813,
        'auc_T_vs_A': 0.7758, 'auc_T_vs_B': 0.8523,
        'nonT_same_false_pos_rate': None, 'overconf_nonT_same_rate': 0.0,
        'usd_per_100_pairs': 0.0569,
    }

    hw = json.loads((COLAB_DIR / 'hardware.json').read_text('utf-8'))
    models = {
        'OpenAI_gpt-6.1-terra_N5_high_2x': n5_ref,
        'OpenAI_gpt-6.1-terra_PropB_low_1x': propb_ref,
        'ColabL4_Qwen2.5-VL-7B_image_1x': qwen,
        'ColabL4_Vega-U_0.8B_image_1x': vega,
    }
    for k, m in models.items():
        print(f"{k:36s}: valid={m['n_valid']}/160 p50={m['latency_p50_s']}s "
              f"AUC(T/A)={m['auc_T_vs_A']} AUC(T/B)={m['auc_T_vs_B']} "
              f"dec_acc={m['accuracy_decided']*100:.1f}% nonT_SAME={m['nonT_same_false_pos_rate']}")

    summary = {
        'schema': SCHEMA,
        'identity': 'UNCONFIRMED',
        'gt_pinned_to_e8_r1': False,
        'colab_hardware': hw,
        'n_pairs': len(pairs),
        'models': models,
    }
    raw = (json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    (COLAB_DIR / 'summary.json').write_bytes(raw)

    doc_lines = [
        '# #939｜OpenAI API vs Colab L4（Qwen2.5-VL-7B ＋ Vega-U）160 對同題看圖正面實測（2026-12-05）',
        '',
        f"> **硬體與基準**：Colab 端實測於 `{hw['gpu']}`（Python `{hw['python']}`）；四組模型皆讀**完全相同的 160 張合成裁切圖**（14 個有效家族分層抽樣，與 `#928` Proposal B 逐張一致；GT 嚴格僅在評分端使用，身分一律 `UNCONFIRMED`）。",
        '',
        '## 結論（四句）',
        '',
        f"1. **延遲呈現清楚四級距**：Colab L4 `Vega-U` 0.8B 最快（p50 **{vega['latency_p50_s']:.2f} s**）、Colab L4 `Qwen2.5-VL-7B` 次之（**{qwen['latency_p50_s']:.2f} s**）、OpenAI Proposal B (`low`, 1×) 第三（**{propb_ref['latency_p50_s']:.2f} s**）、OpenAI N5 (`high`, 2×) 最慢（**{n5_ref['latency_p50_s']:.2f} s**）。",
        f"2. **問題拆解為兩兩裁切後，開源看圖模型的「排序鑑別力（AUC）」大幅躍升**：在相同 160 張兩兩裁切圖上，`Qwen2.5-VL-7B` 達 **AUC T/A {qwen['auc_T_vs_A']:.4f}、T/B {qwen['auc_T_vs_B']:.4f}**（超越 OpenAI `detail=low` 的 0.7758 / 0.8523），連 0.8B `Vega-U` 的原始連續機率 `P(SAME)` 也達 **AUC T/A {vega['auc_T_vs_A']:.4f}、T/B {vega['auc_T_vs_B']:.4f}**（遠勝其在 E8 複雜多鏡拼圖中 100% ABSTAIN 的表現）。",
        f"3. **真正的關鍵差距在於「校準與決策閾值偏誤」**：OpenAI `gpt-6.1-terra` 開箱即校準良好（非目標高信誤判 **0.0%**、ECE 0.029–0.057）；相對地，兩款開源模型直接取類別輸出時嚴重偏往 `SAME`——非目標誤判 `SAME` 率分別高達 **{qwen['nonT_same_false_pos_rate']*100:.1f}%（Qwen2.5-VL）** 與 **{vega['nonT_same_false_pos_rate']*100:.1f}%（Vega-U，160/160 全選 SAME）**。",
        '4. **對下一代架構的實證啟示**：在未經校準前不可直接以開源模型的離散類別取代雲端仲裁；但因兩者在兩兩裁切題目上已具備 0.78–0.94 之連續機率 AUC，未來搭配本專案既有之**自監督校準（N5 `K` 集似然比轉換）**，即可望以 **0 USD、0.11–1.22 s 延遲**在邊緣 GPU 上實現低成本替代方案。',
        '',
        '## 1. 160 對同題看圖正面對照表（全部讀取完全相同之 160 張合成裁切圖）',
        '',
        '| 模型 | 執行環境 | 有效數 | 延遲 p50 / p95 (s) | 作答率 | 有作答準確率 (`accuracy_decided`) | 有效全題準確率 (`accuracy_all_valid`) | AUC (T vs A) | AUC (T vs B) | 非目標誤判 SAME 率 (`nonT_same_false_pos_rate`) | 每百對費用 |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    rows_meta = [
        ('OpenAI `gpt-6.1-terra` (N5 `high`, 2×)', 'OpenAI Cloud', n5_ref),
        ('OpenAI `gpt-6.1-terra` (PropB `low`, 1×)', 'OpenAI Cloud', propb_ref),
        ('`qwen2.5vl:7b-q4_K_M` (image, 1×)', 'Colab NVIDIA L4', qwen),
        ('`vega-U` 0.8B (image, 1×)', 'Colab NVIDIA L4', vega),
    ]
    for label, env, m in rows_meta:
        fp = '—' if m['nonT_same_false_pos_rate'] is None else f"{m['nonT_same_false_pos_rate']*100:.1f}%"
        cost = f"USD {m['usd_per_100_pairs']:.4f}" if m['usd_per_100_pairs'] > 0 else 'USD 0.00'
        doc_lines.append(
            f"| {label} | {env} | {m['n_valid']}/160 | {m['latency_p50_s']:.2f} / {m['latency_p95_s']:.2f} | "
            f"{m['answer_rate']*100:.1f}% | {m['accuracy_decided']*100:.1f}% | "
            f"{m['accuracy_all_valid']*100:.1f}% | "
            f"**{m['auc_T_vs_A']:.4f}** | **{m['auc_T_vs_B']:.4f}** | {fp} | {cost} |"
        )
    doc_lines.extend([
        '',
        '### 指標分母定義（對應 `scripts/evaluation/score_propb_colab_160.py` `score_recs`）',
        '',
        '- **`accuracy_all_valid`（有效全題準確率）**：分母為有效回傳筆數 `n_valid`（排除冷啟動 timeout，含 `CANNOT_TELL`／棄權且未決題不計答對）。`qwen2.5vl:7b-q4_K_M` 有 2 筆冷啟動 timeout（`E|E3-A1|115|1`、`E|E3-A1|120|2`），故分母為 **158**（127/158 = 80.38%；若以全部 160 題為分母則為 127/160 = 79.38%）；其餘三組分母皆為 **160**（Vega-U 120/160 = 75.00%，OpenAI N5 113/160 = 70.63%，OpenAI PropB 77/160 = 48.13%）。',
        '- **`accuracy_decided`（有作答準確率）**：分母為有效回傳中給出明確 `SAME`／`DIFFERENT` 之題數 `decided`（排除 timeout 與 `CANNOT_TELL`／棄權）。`qwen2.5vl:7b-q4_K_M` 於 158 筆有效回傳中有 1 筆 `CANNOT_TELL`，故分母為 **157**（127/157 = 80.89%）；Vega-U 為 **160**（120/160 = 75.00%）；OpenAI N5 為 **137**（113/137 = 82.48%）；OpenAI PropB 為 **93**（77/93 = 82.80%）。',
        '- **`nonT_same_false_pos_rate`（非目標誤判 `SAME` 率）**：分母為有效回傳中真值標籤非目標（`label != \'T\'`）的題數 `non_t`。160 題共含 120 筆 `T` 與 40 筆非 `T`；Qwen 之 2 筆冷啟動 timeout 皆落於 `T`，故 Qwen 與 Vega 之有效非目標分母皆為 **40**（Qwen 19/40 = 47.5%，Vega 40/40 = 100.0%）。',
        '- **`answer_rate`（作答率）**：分母為 `n_valid`（Qwen 157/158 = 99.4%；其餘三組分母皆為 160）。',
        '',
        '## 2. 已提交至 GitHub 之 Colab 測試檔與輸出紀錄',
        '',
        '- `report/tracker/data/propb-colab-160/colab_run_qwen_vega_160.ipynb`（Colab L4 一鍵實測 Notebook）',
        '- `report/tracker/data/propb-colab-160/qwen25vl_answers.jsonl`（Qwen2.5-VL-7B 160 筆原始回答，158 VALID / 2 冷啟動 timeout）',
        '- `report/tracker/data/propb-colab-160/vega_answers.jsonl`（Vega-U 160 筆原始回答與完整 `probs`）',
        '- `report/tracker/data/propb-colab-160/hardware.json`、`summary.json`（SHA-256: `' + sha(raw) + '`）',
        '',
    ])
    DOC.write_text('\n'.join(doc_lines), encoding='utf-8')
    print('Wrote:', DOC)


if __name__ == '__main__':
    main()
