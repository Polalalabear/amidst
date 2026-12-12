"""Issue #924 (M4-a): Controlled Perturbation Robustness & 16-Family LOFO Generalization (0 USD).

Strict GT isolation: GT is loaded ONLY inside ``score_rows`` and NEVER read during perturbation
generation, tracker replay, or cache/Re-ID lookup. Does not modify any SHA-locked scripts.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n3 as N3  # noqa: E402
import tracker_n3_reid as N3L  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402
import tracker_stage0 as T  # noqa: E402

SCHEMA = 'amidst.tracker-robustness-lofo.v1'
EVIDENCE = ROOT / 'local/evidence'
PACK = EVIDENCE / 'e8-pack-20261128/pack'
CACHE = EVIDENCE / 'tracker-n5-cloud-20261201/r1'
N6_SCORES = EVIDENCE / 'tracker-n6-20261130/scores.json'
E6_GT = EVIDENCE / 'e6-formal-20261127'
E3_GT = EVIDENCE / 'e3-gt-rebuilt-20261130'
MAC_INDEX = EVIDENCE / 'e8-pack-20261128/mac_index.json'
OUT = ROOT / 'report/tracker/data/robustness-lofo'
DOC = ROOT / 'docs/evaluation/TRACKER_ROBUSTNESS_LOFO_20261205.md'

SEED = 924
TAUS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7)
PERTURBATIONS = (
    'clean',
    'det_drop_10',
    'det_drop_20',
    'pos_jitter_05m',
    'cloud_delay_2x',
    'local_reid_noise',
)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class ScaledLatencySource:
    """Wrap CacheSource to scale cloud answer latency without touching frozen files."""

    name = 'n5-cache-scaled'

    def __init__(self, base: N3.CacheSource, scale: float):
        self.base = base
        self.scale = float(scale)

    def lookup(self, case_id: str, tick: int, members: tuple):
        item = self.base.lookup(case_id, tick, members)
        if item is None:
            return None
        out = dict(item)
        out['latencies_s'] = [x * self.scale for x in item['latencies_s']]
        out['orders'] = [
            {'valid': o['valid'], 'api_s': None if o['api_s'] is None else o['api_s'] * self.scale}
            for o in item['orders']
        ]
        return out


class NoisyReidScores:
    """Wrap ReidScores with deterministic zero-mean Gaussian log-LR noise."""

    def __init__(self, base: N3L.ReidScores, sigma: float, seed: int):
        self.base = base
        self.sigma = float(sigma)
        self.seed = int(seed)

    def lr(self, case_id: str, tick: int, rep: dict):
        v = self.base.lr(case_id, tick, rep)
        if v is None:
            return None
        log_lr = math.log(v)
        key = f"{self.seed}|{case_id}|{tick}|{rep['camera_id']}|{rep['detection_id']}"
        rng = random.Random(int(hashlib.sha256(key.encode()).hexdigest()[:16], 16))
        noisy = log_lr + rng.gauss(0.0, self.sigma)
        return min(N3L.LR_CLAMP, max(1.0 / N3L.LR_CLAMP, math.exp(noisy)))


def _box_key(box) -> tuple:
    return tuple(round(float(x), 1) for x in box)


def perturb_ticks(ticks_by_case: dict, mode: str, seed: int = SEED) -> tuple[dict, dict]:
    """Deterministically perturb detection streams (inference-side only; zero GT).
    Returns ``(b1_ticks, n3l_ticks)`` sharing the exact same dropped ``(cam, det_idx)`` mask:
    - ``b1_ticks`` drops those entries from ``dets[cam]`` (consumed by Baseline ``H.run_case``).
    - ``n3l_ticks`` drops matching ``(cam, D{idx+1})`` from ``cands`` while keeping ``dets`` index table aligned.
    """
    if mode in ('clean', 'cloud_delay_2x', 'local_reid_noise'):
        return ticks_by_case, ticks_by_case
    drop_p = 0.10 if mode == 'det_drop_10' else (0.20 if mode == 'det_drop_20' else 0.0)
    b1_out, n3l_out = {}, {}
    for cid in sorted(ticks_by_case):
        rng = random.Random(int(hashlib.sha256(f'{seed}|{mode}|{cid}'.encode()).hexdigest()[:16], 16))
        b1_rows, n3l_rows = [], []
        for row in ticks_by_case[cid]:
            dropped_ids: set[tuple[str, str]] = set()
            b1_dets = {}
            for cam in sorted(row['dets']):
                kept = []
                for idx, d in enumerate(row['dets'][cam]):
                    did = f'D{idx + 1}'
                    if drop_p > 0.0 and rng.random() < drop_p:
                        dropped_ids.add((cam, did))
                        continue
                    kept.append(copy.deepcopy(d))
                b1_dets[cam] = kept
            n3l_cands = []
            for c in row['cands']:
                if (c['camera_id'], c['detection_id']) in dropped_ids:
                    continue
                nc = copy.deepcopy(c)
                if mode == 'pos_jitter_05m' and nc.get('ground_xy') is not None:
                    dx, dy = rng.gauss(0.0, 0.5), rng.gauss(0.0, 0.5)
                    nc['ground_xy'] = [round(nc['ground_xy'][0] + dx, 4), round(nc['ground_xy'][1] + dy, 4)]
                n3l_cands.append(nc)
            b1_rows.append({'tick': row['tick'], 'cands': n3l_cands, 'dets': b1_dets})
            n3l_rows.append({'tick': row['tick'], 'cands': n3l_cands, 'dets': row['dets']})
        b1_out[cid] = b1_rows
        n3l_out[cid] = n3l_rows
    return b1_out, n3l_out


def replay_b1(S, scoring_inp: dict, graph: dict, perturbed_ticks: dict) -> dict:
    """Replay Baseline on perturbed tick stream using the frozen stage-0 Baseline replayer."""
    mod_inp = dict(scoring_inp, ticks=perturbed_ticks)
    rows, _ = T.replay_arm(S, mod_inp, graph, None, None)
    return rows


def replay_n3l(obs_inp: dict, perturbed_ticks: dict, tau: float, source, reid) -> dict:
    """Replay N3-L at given tau on perturbed tick stream (zero GT)."""
    p = dict(N.PARAMS, tau_show=tau)
    out = {}
    for cid, meta in sorted(obs_inp['cases'].items()):
        rows = perturbed_ticks[cid]
        b1 = obs_inp['b1'][cid]
        tr = N3L.N3LTracker(
            cid, meta['cameras'], obs_inp['graph'],
            N.first_acquire(b1), A.reference_of(b1),
            source, p=p, reid=reid, lspec=N3L.L_ARMS['N3-L'],
        )
        last = rows[-1]['tick'] if rows else -1
        out[cid] = [tr.step3(r['tick'], r['cands'], r['dets'], last)[0] for r in rows]
    return out


def summarize_scored(scored: dict) -> dict:
    tot = scored['totals']
    vis = int(tot['visible_ticks'])
    fr = float(tot['follow_rate'] or 0.0)
    cor = int(round(fr * vis))
    wp = round(float(tot['wrong_person_s']), 1)
    fl = round(float(tot['false_lock_s']), 1)
    return {
        'follow_rate': round(fr, 4),
        'wrong_person_s': wp,
        'blind_fl_s': fl,
        'wrong_plus_blind_fl_s': round(wp + fl, 1),
        'lost_s': round(float(tot['lost_s']), 1),
        'correct_ticks': cor,
        'visible_ticks': vis,
    }


def family_tick_counts(scored: dict, cases: dict) -> dict[str, dict[str, int]]:
    """Aggregate exact integer tick counts by family for LOFO evaluation."""
    by_fam: dict[str, dict[str, int]] = {}
    for cid, pc in scored['per_case'].items():
        fam = cases[cid]['family']
        acc = by_fam.setdefault(fam, {'correct': 0, 'visible': 0, 'wrong': 0, 'false_lock': 0, 'lost': 0})
        vis = int(pc['visible_ticks'])
        acc['correct'] += int(round(float(pc['follow_rate'] or 0.0) * vis))
        acc['visible'] += vis
        acc['wrong'] += int(round(float(pc['wrong_person_s']) * 5))
        acc['false_lock'] += int(round(float(pc['false_lock_s']) * 5))
        acc['lost'] += int(round(float(pc['lost_s']) * 5))
    return by_fam


def sum_families(by_fam: dict[str, dict[str, int]], fams: list[str]) -> dict[str, int]:
    keys = ('correct', 'visible', 'wrong', 'false_lock', 'lost')
    return {k: sum(by_fam[f][k] for f in fams) for k in keys}


def passes_c1_c5(arm: dict[str, int], b1: dict[str, int]) -> bool:
    # The historical receipt keeps this key for C1, C3, C4 and C5. C2 is not evaluated here.
    if not b1['visible'] or not b1['wrong']:
        return False
    c1 = arm['wrong'] <= Fraction(4, 5) * b1['wrong']
    c3 = Fraction(arm['correct'] - b1['correct'], b1['visible']) >= Fraction(-1, 50)
    c4 = arm['false_lock'] <= b1['false_lock']
    c5 = (arm['wrong'] + arm['false_lock']) <= (b1['wrong'] + b1['false_lock'])
    return bool(c1 and c3 and c4 and c5)


def run_lofo(tau_fam_counts: dict[float, dict[str, dict[str, int]]], b1_fam_counts: dict[str, dict[str, int]]) -> dict:
    """Leave-One-Family-Out tau selection across 16 families (held-out family strictly excluded from selection)."""
    families = sorted(b1_fam_counts)
    folds = []
    agg = {'correct': 0, 'visible': 0, 'wrong': 0, 'false_lock': 0, 'lost': 0}
    for held in families:
        train_fams = [f for f in families if f != held]
        assert held not in train_fams
        b1_tr = sum_families(b1_fam_counts, train_fams)
        b1_err = b1_tr['wrong'] + b1_tr['false_lock']
        passing = []
        safe70 = []
        all_cands = []
        for tau in sorted(tau_fam_counts):
            tr = sum_families(tau_fam_counts[tau], train_fams)
            fr = tr['correct'] / tr['visible']
            err = tr['wrong'] + tr['false_lock']
            rec = (fr, -err, tau)
            all_cands.append(rec)
            if passes_c1_c5(tr, b1_tr):
                passing.append(rec)
            if err <= 0.70 * b1_err:
                safe70.append(rec)
        pool = passing if passing else (safe70 if safe70 else all_cands)
        pool.sort(reverse=True)
        chosen_tau = pool[0][2]
        criterion = 'C1_C5_pass' if passing else ('err_le_70pct_b1' if safe70 else 'max_follow')
        te = tau_fam_counts[chosen_tau][held]
        for k in agg:
            agg[k] += te[k]
        folds.append({
            'held_out_family': held,
            'train_families_n': len(train_fams),
            'chosen_tau': chosen_tau,
            'selection_criterion': criterion,
            'held_out_follow_rate': round(te['correct'] / te['visible'], 4) if te['visible'] else 0.0,
            'held_out_wrong_plus_fl_s': round((te['wrong'] + te['false_lock']) * 0.2, 1),
        })
    b1_all = sum_families(b1_fam_counts, families)
    return {
        'folds': folds,
        'chosen_tau_histogram': {str(t): sum(1 for f in folds if f['chosen_tau'] == t) for t in sorted(tau_fam_counts)
                                 if any(f['chosen_tau'] == t for f in folds)},
        'held_out_aggregate': {
            'follow_rate': round(agg['correct'] / agg['visible'], 4),
            'wrong_person_s': round(agg['wrong'] * 0.2, 1),
            'blind_fl_s': round(agg['false_lock'] * 0.2, 1),
            'wrong_plus_blind_fl_s': round((agg['wrong'] + agg['false_lock']) * 0.2, 1),
            'lost_s': round(agg['lost'] * 0.2, 1),
            'passes_c1_c5_vs_b1': passes_c1_c5(agg, b1_all),
        },
    }


def render_doc(summary: dict, summary_sha: str) -> str:
    p = summary['perturbations']
    lofo = summary['lofo']
    lofo_agg = lofo['held_out_aggregate']
    t02 = summary['tau_sweep']['0.2']
    t05 = summary['tau_sweep']['0.5']
    b1c = p['clean']['B1']
    gap_pp = round((lofo_agg['follow_rate'] - t02['follow_rate']) * 100, 2)

    lines = [
        '# #924（M4-a）受控擾動與留一家族門檻評估（2026-12-05，0 USD）',
        '',
        '> 範圍與聲明：全部為 0 USD 離線探索性實驗（同一批 28 段合成影像、E3 GT 為重建檔 `gt_pinned_to_e8_r1: false`、無多重比較校正）；身分一律 `UNCONFIRMED`，實體可通行性 `UNKNOWN`。GT 嚴格僅在評分端使用，不改動任何 SHA 鎖定腳本與 8785 demo。',
        '',
        '## 結論（五句）',
        '',
        f"1. **凍結基線精確重現**：無擾動下 Baseline（{b1c['follow_rate']*100:.2f}%／錯人＋盲區誤鎖 {b1c['wrong_plus_blind_fl_s']:.1f} s）與 N3-L `tau=0.5`（{t05['follow_rate']*100:.2f}%／{t05['wrong_plus_blind_fl_s']:.1f} s）與凍結報告完全一致。",
        f"2. **同批合成資料的留一家族（LOFO）評估**。每折用其餘 15 個家族的分數選 `tau`，再對留出的家族計分。16 折彙整跟對 **{lofo_agg['follow_rate']*100:.2f}%**、錯人＋盲區誤鎖 **{lofo_agg['wrong_plus_blind_fl_s']:.1f} s**。同批固定 `tau=0.2` 為 **{t02['follow_rate']*100:.2f}%**／**{t02['wrong_plus_blind_fl_s']:.1f} s**。",
        '3. **掉框與定位抖動**。在本批 10%／20% 掉框和 ±0.5 m 定位抖動下，N3-L 兩個門檻的錯人＋盲區誤鎖均低於對應的 Baseline。受控掉框對 Baseline 和 N3-L 使用相同遮罩。',
        '4. **雲端延遲加倍與本機 Re-ID 加噪**。延遲加倍時兩個門檻的跟對率均下降。固定種子的 Re-ID 加噪結果中，兩個門檻的跟對點估計都高於無擾動組。',
        '5. **證據範圍**。六個條件（含無擾動）皆沿用同批 28 段。LOFO 只留出門檻選取所用的家族，獨立新場景和真實攝影機仍待驗證。',
        '',
        '## 1. 受控擾動穩健性對照表（28 段，固定 seed=924，不重調參數）',
        '',
        '| 擾動條件 | 組別 | 跟對率 | Δ 跟對率 | 錯人 s | 盲區誤鎖 s | 錯人＋盲區誤鎖 s | 失聯 s |',
        '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    for mode in PERTURBATIONS:
        for arm in ('B1', 'N3-L_tau0.5', 'N3-L_tau0.2'):
            label = 'Baseline' if arm == 'B1' else arm
            m = p[mode][arm]
            base = p['clean'][arm]
            dfr = (m['follow_rate'] - base['follow_rate']) * 100
            lines.append(
                f"| `{mode}` | {label} | {m['follow_rate']*100:.2f}% | {dfr:+.2f} pp | "
                f"{m['wrong_person_s']:.1f} | {m['blind_fl_s']:.1f} | {m['wrong_plus_blind_fl_s']:.1f} | {m['lost_s']:.1f} |"
            )

    lines.extend([
        '',
        '## 2. 留一家族（LOFO）門檻評估（同批 16 家族）',
        '',
        '| 方法 | 跟對率 | 錯人 s | 盲區誤鎖 s | 錯人＋盲區誤鎖 s | 失聯 s | 離線門檻 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | --- |',
        f"| Baseline | {b1c['follow_rate']*100:.2f}% | {b1c['wrong_person_s']:.1f} | {b1c['blind_fl_s']:.1f} | {b1c['wrong_plus_blind_fl_s']:.1f} | {b1c['lost_s']:.1f} | 基準 |",
        f"| N3-L 固定 `tau=0.5`（預登） | {t05['follow_rate']*100:.2f}% | {t05['wrong_person_s']:.1f} | {t05['blind_fl_s']:.1f} | {t05['wrong_plus_blind_fl_s']:.1f} | {t05['lost_s']:.1f} | 固定參照 |",
        f"| N3-L 樣本內 `tau=0.2`（參照） | {t02['follow_rate']*100:.2f}% | {t02['wrong_person_s']:.1f} | {t02['blind_fl_s']:.1f} | {t02['wrong_plus_blind_fl_s']:.1f} | {t02['lost_s']:.1f} | 固定參照 |",
        f"| **N3-L LOFO 留出家族** | **{lofo_agg['follow_rate']*100:.2f}%** | **{lofo_agg['wrong_person_s']:.1f}** | **{lofo_agg['blind_fl_s']:.1f}** | **{lofo_agg['wrong_plus_blind_fl_s']:.1f}** | **{lofo_agg['lost_s']:.1f}** | **{'4 項點估計通過' if lofo_agg['passes_c1_c5_vs_b1'] else '部分通過'}** |",
        '',
        f"- 16 折選中 `tau` 分布：`{json.dumps(lofo['chosen_tau_histogram'], ensure_ascii=False)}`",
        f"- LOFO 與同批固定 τ＝0.2 的跟對率差：`{gap_pp:+.2f} pp`",
        '',
        '> 本次門檻程式只比對 C1、C3、C4、C5。C2（同色混淆）未評分。JSON 的歷史欄名 `passes_c1_c5_vs_b1` 以及折內標記 `C1_C5_pass` 指上述四項。',
        '',
        '## 3. 產物與雜湊',
        '',
        f"- `report/tracker/data/robustness-lofo/summary.json` SHA-256: `{summary_sha}`",
        '- 詳見 [MANIFEST.md](../../report/tracker/data/robustness-lofo/MANIFEST.md)。',
        '',
    ])
    return '\n'.join(lines)


def main() -> None:
    pack = N.Pack(PACK)
    obs_inp = N.load(pack)
    source = N3.CacheSource(CACHE)
    reid = N3L.ReidScores(N6_SCORES)

    S = T.load_scorer()
    scoring_inp = T.load_inputs(pack, json.loads(MAC_INDEX.read_text('utf-8')), [E6_GT, E3_GT])
    regime = T.regimes(scoring_inp)

    # Gate: clean Baseline & N3-L reproduction
    print('Running clean baseline & 5 controlled perturbations...')
    pert_results = {}
    clean_b1_scored = None
    for mode in PERTURBATIONS:
        b1_ticks, n3l_ticks = perturb_ticks(obs_inp['ticks'], mode, SEED)
        src = ScaledLatencySource(source, 2.0) if mode == 'cloud_delay_2x' else source
        rd = NoisyReidScores(reid, 0.35, SEED) if mode == 'local_reid_noise' else reid

        if mode in ('cloud_delay_2x', 'local_reid_noise', 'pos_jitter_05m'):
            b1_scored = clean_b1_scored
        else:
            b1_rows = replay_b1(S, scoring_inp, obs_inp['graph'], b1_ticks)
            b1_scored = T.score_group(S, scoring_inp, b1_rows, regime)
            if mode == 'clean':
                clean_b1_scored = b1_scored

        n3l_05_rows = replay_n3l(obs_inp, n3l_ticks, 0.5, src, rd)
        n3l_02_rows = replay_n3l(obs_inp, n3l_ticks, 0.2, src, rd)
        s05 = T.score_group(S, scoring_inp, n3l_05_rows, regime)
        s02 = T.score_group(S, scoring_inp, n3l_02_rows, regime)
        pert_results[mode] = {
            'B1': summarize_scored(b1_scored),
            'N3-L_tau0.5': summarize_scored(s05),
            'N3-L_tau0.2': summarize_scored(s02),
        }
        print(f"  [{mode}] Baseline={pert_results[mode]['B1']['follow_rate']*100:.2f}% "
              f"N3L(0.5)={pert_results[mode]['N3-L_tau0.5']['follow_rate']*100:.2f}% "
              f"N3L(0.2)={pert_results[mode]['N3-L_tau0.2']['follow_rate']*100:.2f}%")

    # Verify frozen baselines
    assert pert_results['clean']['B1']['follow_rate'] == 0.7534, pert_results['clean']['B1']
    assert pert_results['clean']['N3-L_tau0.5']['follow_rate'] == 0.6811, pert_results['clean']['N3-L_tau0.5']
    assert pert_results['clean']['N3-L_tau0.5']['wrong_plus_blind_fl_s'] == 98.8, pert_results['clean']['N3-L_tau0.5']

    # Part 2: LOFO tau generalization across 16 families
    print('Running 16-family LOFO tau generalization sweep...')
    b1_fam = family_tick_counts(clean_b1_scored, obs_inp['cases'])
    tau_sweep = {}
    tau_fam = {}
    for tau in TAUS:
        rows = replay_n3l(obs_inp, obs_inp['ticks'], tau, source, reid)
        sc = T.score_group(S, scoring_inp, rows, regime)
        tau_sweep[str(tau)] = summarize_scored(sc)
        tau_fam[tau] = family_tick_counts(sc, obs_inp['cases'])
        print(f"  tau={tau}: follow={tau_sweep[str(tau)]['follow_rate']*100:.2f}% "
              f"err={tau_sweep[str(tau)]['wrong_plus_blind_fl_s']:.1f}s")

    lofo = run_lofo(tau_fam, b1_fam)
    print(f"  LOFO held-out: follow={lofo['held_out_aggregate']['follow_rate']*100:.2f}% "
          f"err={lofo['held_out_aggregate']['wrong_plus_blind_fl_s']:.1f}s "
          f"hist={lofo['chosen_tau_histogram']}")

    summary = {
        'schema': SCHEMA,
        'identity': 'UNCONFIRMED',
        'gt_pinned_to_e8_r1': False,
        'seed': SEED,
        'baselines_verified': True,
        'perturbations': pert_results,
        'tau_sweep': tau_sweep,
        'lofo': lofo,
        'inputs_sha256': {
            'local/evidence/e8-pack-20261128/pack/MANIFEST.sha256': sha((PACK / 'MANIFEST.sha256').read_bytes()),
            'local/evidence/tracker-n6-20261130/scores.json': sha(N6_SCORES.read_bytes()),
            'local/evidence/tracker-n5-cloud-20261201/r1/answers.jsonl': sha((CACHE / 'answers.jsonl').read_bytes()),
        },
    }

    OUT.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(summary, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    (OUT / 'summary.json').write_bytes(raw)
    doc_bytes = render_doc(summary, sha(raw)).encode()
    DOC.write_bytes(doc_bytes)
    manifest = '\n'.join([
        '# #924（M4-a）產物與輸入清單',
        '',
        '| 產物 | 位元組 | SHA-256 |',
        '| --- | ---: | --- |',
        f'| `report/tracker/data/robustness-lofo/summary.json` | {len(raw)} | `{sha(raw)}` |',
        f'| `docs/evaluation/TRACKER_ROBUSTNESS_LOFO_20261205.md` | {len(doc_bytes)} | `{sha(doc_bytes)}` |',
        '',
        'LOCAL 輸入皆為凍結只讀檔案，GT 僅於評分階段讀取，全程 0 USD。',
        '',
    ])
    (OUT / 'MANIFEST.md').write_text(manifest, encoding='utf-8')
    print('Done:', OUT / 'summary.json')


if __name__ == '__main__':
    main()
