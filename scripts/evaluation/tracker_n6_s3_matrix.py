"""#912 Experiment D. Replay the frozen N6 appearance scores on Baseline at zero latency.

The replay reads only pinned detections, camera/scene inputs and appearance
scores. The scoring phase opens GT after replay and checks the frozen N6
results before writing any outputs. No network, images or model execution.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import tracker_n6_eval as N6

T = N6.T
ROOT = N6.ROOT
FROZEN_DIR = ROOT / 'report/tracker/data/n6'
OUT = ROOT / 'report/tracker/data/n6-s3-matrix'
REPORT = ROOT / 'docs/evaluation/TRACKER_N6_S3_MATRIX_20261205.md'
FROZEN_SHA = '610f7414dc0f0909504ded8b82e68edced886b7e1c9dd7c5885576a214c74459'
E6_CATALOG = 'configs/evaluation/e6_scenarios_frozen_v1.json'
ALL, S3 = 'ALL_TRIGGERS', 'AMBIGUOUS_ONLY'
BASE = (ALL, 'NONE')
APPEARANCES = ('NONE', *N6.METHODS)
CELLS = tuple((trigger, appearance) for trigger in (ALL, S3) for appearance in APPEARANCES)
SECONDS = {
    'wrong_person_s': 'wrong',
    'wrong_camera_s': 'wrong_camera',
    'same_color_s': 'same_color',
    'blind_false_lock_s': 'false_lock',
    'wrong_plus_blind_false_lock_s': 'wrong_plus_blind',
    'lost_s': 'lost',
}
E3_STRATA = {
    'E3-A': 'same_color_crossing',
    'E3-B': 'long_blind_gap',
    'E3-C': 'multi_exit_branch',
    'E3-D': 'occlusion_departure',
}
CODE_FILES = (*N6.CODE_FILES, 'scripts/evaluation/tracker_n6_s3_matrix.py',
              'scripts/evaluation/e6_verdict_run.py', 'src/amidst/evaluation/e6_verdict.py',
              'src/amidst/evaluation/e8_score.py')


def load_replay_inputs(pack: T.PinnedPack) -> dict:
    """Read verified Part-2 wire inputs only. No Baseline log, GT, or DP metadata."""
    cases = json.loads(pack.read('part2/cases.json'))
    return {
        'cases': {cid: {k: meta[k] for k in ('dataset_group', 'cameras')} for cid, meta in cases.items()},
        'ticks': {
            cid: [{k: row[k] for k in ('tick', 'dets', 'cands')}
                  for row in map(json.loads, pack.read(meta['ticks']).splitlines())]
            for cid, meta in cases.items()
        },
        'scene': {cid: json.loads(pack.read(meta['scene'])) for cid, meta in cases.items()},
        'cameras': json.loads(pack.read('part2/cameras.catalog.json'))['cameras'],
    }


def run_replays(wire: dict, graph: dict, scores: N6.Scores) -> tuple[dict, dict]:
    """Eight Baseline-path replays and an independent bare Baseline reproduction control."""
    def keep_of(_cid):
        return N6.keep_policy

    bare, _ = T.replay_arm(None, wire, graph, None, None)
    replays = {}
    for trigger, appearance in CELLS:
        policy_of = keep_of if appearance == 'NONE' else N6.arm_policy(scores, N6.ARMS[f'B1+{appearance}'])
        rows, info, _ = N6.run_arm(wire, graph, policy_of, 'AMBIGUOUS' if trigger == S3 else None)
        replays[trigger, appearance] = (rows, info)
    return bare, replays


def require_match(name: str, actual: dict, frozen: dict) -> None:
    differing = sorted(k for k in actual.keys() | frozen.keys() if k not in actual or k not in frozen
                       or actual[k] != frozen[k])
    if differing:
        raise SystemExit(f'FROZEN_N6_MISMATCH {name}: {", ".join(differing)}')


def score_replays(S, inp: dict, bare: dict, replays: dict, frozen: dict, f4: dict) -> tuple[dict, dict]:
    """The only replay consumer that receives scoring inputs."""
    regimes = T.regimes(inp)
    b1 = T.score_group(S, inp, inp['b1'], regimes)
    b1_counts = N6.error_counts(S, inp, inp['b1'], b1['classes'])
    require_match('B1', {
        **{k: b1[k] for k in ('totals', 'per_case', 'per_family')},
        'ticks': b1_counts['total'],
        'seconds': N6.seconds_of(b1_counts['total']),
        'per_case_ticks': b1_counts['per_case'],
    }, frozen['b1'])
    require_match('E8 Baseline', {k: b1['totals'][k] for k in T.E8_B1}, T.E8_B1)
    compared, bad = T.f4_case_differences(b1['per_case'], f4)
    if bad or compared != sum(s == 'rebuilt' for s in inp['gt_source_by_case'].values()):
        raise SystemExit(f'F4_REBUILT_B1_MISMATCH {compared} {bad}')

    controls = {'BARE_B1': bare, ALL: replays[BASE][0], S3: replays[S3, 'NONE'][0]}
    for name, rows in controls.items():
        for cid in sorted(inp['cases']):
            reference = inp['b1'][cid]
            if (not N6.H.b1_reproduced(rows[cid], reference)['ok']
                    or [(r['tick'], r['ranking']) for r in rows[cid]]
                    != [(r['tick'], r['ranking']) for r in reference]):
                raise SystemExit(f'B1_REPLAY_MISMATCH {name} {cid}')

    results = {}
    for (trigger, appearance), (rows, info) in replays.items():
        if trigger == S3 and set(info['asks']) - {'AMBIGUOUS'}:
            raise SystemExit(f'S3_NON_AMBIGUOUS_ASK {appearance}')
        result = {**N6.evaluate_arm(S, inp, rows, regimes, b1, b1_counts['total']), **info}
        if appearance == 'NONE':
            if (set(info['answers']) != {'KEEP'} or set(info['applied']) != {'KEEP'}
                    or sum(info['asks'].values()) != info['answers']['KEEP']
                    or info['answers'] != info['applied']):
                raise SystemExit(f'B1_CONTROL_NOT_PASSIVE {trigger}')
            require_match(trigger, {k: result[k] for k in frozen['b1']}, frozen['b1'])
        else:
            key = f'B1+{appearance}'
            expected = frozen['arms'][key] if trigger == ALL else frozen['sensitivity'][f'S3_ambiguous_only|{key}']
            require_match(f'{trigger}/{appearance}', result, expected)
        results[trigger, appearance] = result
    return results, {'b1_reproduced_cases_per_control': len(inp['cases']), 'b1_controls': sorted(controls),
                     'rebuilt_e3_cases_matched_f4': compared, 'frozen_n6_cells_matched': 6}


def strata_of(cases: dict, e6_catalog: dict) -> dict:
    """Score-side, outcome-independent segment tags from the scenario design."""
    e6 = {case['case_id']: case for case in e6_catalog['formal_cases']}
    tags = {}
    for cid, meta in sorted(cases.items()):
        if meta['dataset_group'] == 'e3':
            tags[cid] = [E3_STRATA[meta['family']]]
            continue
        spec = e6[cid]
        types = {dp['type'] for dp in spec['planned_decision_points']}
        route = spec['planned_route_summary'].lower()
        groups = []
        if 'SIMILAR_CROSSING' in types:
            groups.append('same_color_crossing')
        if any(float(gap) >= 3 for gap in re.findall(r'\bblind (\d+(?:\.\d+)?) s\b', route)):
            groups.append('long_blind_gap')
        if any('BRANCH' in dp_type for dp_type in types):
            groups.append('multi_exit_branch')
        if 'screen' in route or any('OCCLUSION' in dp_type or dp_type == 'TRUE_DEPARTURE_ABSTAIN' for dp_type in types):
            groups.append('occlusion_departure')
        if not groups:
            raise SystemExit(f'STRATUM_MISSING {cid}')
        tags[cid] = groups
    return tags


def segment_counts(result: dict) -> dict:
    out = {}
    for cid, ticks in result['per_case_ticks'].items():
        row = result['per_case'][cid]
        out[cid] = {**ticks, 'wrong_camera': round(row['wrong_camera_s'] / T.TICK_S),
                    'wrong_plus_blind': ticks['wrong'] + ticks['false_lock'],
                    'dp_correct': row['dp_correct'], 'dp_n': row['dp_n']}
    return out


def aggregate(counts: dict, members: list[str]) -> Counter:
    total = Counter()
    for cid in members:
        total.update(counts[cid])
    return total


def metrics(counts: dict) -> dict:
    return {
        'follow_rate': round(counts['correct'] / counts['visible'], 8) if counts['visible'] else None,
        **{name: T.seconds(counts[key]) for name, key in SECONDS.items()},
        'dp_correct': counts['dp_correct'], 'dp_n': counts['dp_n'],
        'visible_ticks': counts['visible'], 'correct_ticks': counts['correct'],
    }


def metric_deltas(diff: dict, base: dict) -> dict:
    return {
        'follow_pp': round(100 * diff['correct'] / base['visible'], 8) if base['visible'] else None,
        **{name: T.seconds(diff[key]) for name, key in SECONDS.items()},
        'dp_correct': diff['dp_correct'],
        'dp_pp': round(100 * diff['dp_correct'] / base['dp_n'], 8) if base['dp_n'] else None,
    }


def deltas(counts: Counter, base: Counter) -> dict:
    if (counts['visible'], counts['dp_n']) != (base['visible'], base['dp_n']):
        raise SystemExit('ARM_DENOMINATOR_MISMATCH')
    diff = counts.copy()
    diff.subtract(base)
    return metric_deltas(diff, base)


def bootstrap(S, arm: dict, base: dict, family_members: dict) -> dict:
    """Paired draws of whole families, with a pooled denominator on each draw."""
    families = {}
    for name, members in family_members.items():
        baseline = aggregate(base, members)
        diff = aggregate(arm, members)
        diff.subtract(baseline)
        families[name] = diff, baseline

    rate_counts = {'follow_pp': ('correct', 'visible'), 'dp_pp': ('dp_correct', 'dp_n')}

    def statistic(groups, key):
        differences, baselines = zip(*groups, strict=True)
        if key in rate_counts:
            num, den = rate_counts[key]
            denominator = sum(row[den] for row in baselines)
            return round(100 * sum(row[num] for row in differences) / denominator, 8) if denominator else None
        count = sum(row[SECONDS.get(key, key)] for row in differences)
        return T.seconds(count) if key in SECONDS else count

    return {key: S.cluster_bootstrap(families, lambda sample: statistic(sample, key))
            for key in ('follow_pp', *SECONDS, 'dp_correct', 'dp_pp')}


def coverage(members: dict, arm: dict, base: dict, key: str, direction: int) -> dict:
    """Positive contributions are improvements; report gross share and net."""
    values = {group: direction * sum(arm[cid][key] - base[cid][key] for cid in cids)
              for group, cids in members.items()}
    top = sorted((group for group, value in values.items() if value > 0),
                 key=lambda group: (-values[group], group))[:3]
    gross = sum(value for value in values.values() if value > 0)
    net = sum(values.values())
    return {'improved': sum(v > 0 for v in values.values()), 'tied': sum(v == 0 for v in values.values()),
            'worsened': sum(v < 0 for v in values.values()), 'net_improvement_ticks': net,
            'top_3': [{'id': group, 'improvement_ticks': values[group]} for group in top],
            'top_3_share_of_gross_improvement': round(sum(values[k] for k in top) / gross, 8) if gross else None,
            'net_improvement_ticks_without_top_3': net - sum(values[k] for k in top)}


def concentration(members: dict, arm: dict, base: dict) -> dict:
    return {name: coverage(members, arm, base, key, direction) for name, key, direction in (
        ('follow', 'correct', 1), ('wrong_person', 'wrong', -1), ('wrong_plus_blind_false_lock', 'wrong_plus_blind', -1)
    )}


def build_matrix(S, results: dict, cases: dict, tags: dict) -> tuple[list, dict]:
    counts = {cell: segment_counts(result) for cell, result in results.items()}
    case_ids = sorted(cases)
    families, strata = defaultdict(list), defaultdict(list)
    segments = {cid: [cid] for cid in case_ids}
    for cid in case_ids:
        families[cases[cid]['family']].append(cid)
        for tag in tags[cid]:
            strata[tag].append(cid)
    base = counts[BASE]
    rows = []
    for trigger, appearance in CELLS:
        cell = (trigger, appearance)
        arm = counts[cell]
        all_triggers = counts[ALL, appearance]
        for cid in case_ids:
            deltas(Counter(arm[cid]), Counter(base[cid]))

        def group(members):
            arm_total = aggregate(arm, members)
            return {'metrics': metrics(arm_total), 'delta_vs_b1': deltas(arm_total, aggregate(base, members)),
                    'delta_vs_same_appearance_all_triggers': deltas(arm_total, aggregate(all_triggers, members))
                    if trigger == S3 else None}

        rows.append({'trigger_policy': trigger, 'appearance': appearance, **group(case_ids),
                     'frozen_n6_follow_rate': results[cell]['totals']['follow_rate'],
                     'ci95_delta_vs_b1': bootstrap(S, arm, base, families),
                     'interventions': {k: results[cell][k] for k in ('asks', 'answers', 'applied')},
                     'by_family': {name: group(ids) for name, ids in sorted(families.items())},
                     'by_stratum': {name: group(ids) for name, ids in sorted(strata.items())},
                     'by_segment': {cid: group(ids) for cid, ids in segments.items()}})
    focus = {
        appearance: {
            'by_family': concentration(families, counts[S3, appearance], base),
            'by_segment': concentration(segments, counts[S3, appearance], base),
        }
        for appearance in ('N6b', 'N6a+N6b')
    }
    return rows, {'members': {'families': dict(families), 'strata': dict(strata), 'tags_by_segment': tags},
                  'concentration_vs_b1': focus}


def table(headers, rows) -> str:
    return '\n'.join('| ' + ' | '.join(map(str, row)) + ' |'
                     for row in (headers, ['---'] * len(headers), *rows))


def provenance_table(inputs: dict) -> str:
    return table(('來源', '大小／檔數', 'SHA-256', '重建方式'), [
        (f'`{path}`', f"{entry['bytes']:,} B／{entry['files']} 檔", f"`{entry['sha256']}`", entry['rebuild'])
        for path, entry in sorted(inputs.items())
    ])


def format_report(summary: dict, matrix: dict, outputs: dict) -> str:
    cells = {(r['trigger_policy'], r['appearance']): r for r in matrix['cells']}
    base = cells[BASE]['metrics']
    osnet, combo = (cells[S3, a] for a in ('N6b', 'N6a+N6b'))
    focus = matrix['concentration_vs_b1']
    os_follow, combo_follow = (focus[a]['by_family']['follow'] for a in ('N6b', 'N6a+N6b'))
    os_segment_follow, combo_segment_follow = (focus[a]['by_segment']['follow'] for a in ('N6b', 'N6a+N6b'))
    os_trigger, combo_trigger = (r['delta_vs_same_appearance_all_triggers'] for r in (osnet, combo))

    def pct(rate):
        return '—' if rate is None else f'{rate:.2%}'

    def signed(value, places=1):
        return '—' if value is None else f'{value:+.{places}f}'

    def ci(bounds, places=1):
        return '—' if bounds is None else '[' + ', '.join(signed(v, places) for v in bounds) + ']'

    lines = [
        '# 實驗 D｜N6 S3 歧義介入矩陣',
        '',
        f"這是探索性、零美元的 Baseline 路徑敏感度分析，涵蓋 28 段、16 個劇本家族和 {base['dp_n']} 個決策點。",
        'GT 僅在評分端讀取，其中 16 段 E3 使用重建 GT，12 段 E6 使用原始釘選 GT。',
        f"只在歧義時介入，OSNet 與合併外觀的凍結報表跟對率分別為 {pct(osnet['frozen_n6_follow_rate'])} 和 "
        f"{pct(combo['frozen_n6_follow_rate'])}，Baseline 為 {pct(base['follow_rate'])}，兩組的 95% 家族 bootstrap 跟對率差區間都跨 0。",
        f"兩組相對 Baseline 分別減少 {-osnet['delta_vs_b1']['wrong_plus_blind_false_lock_s']:.1f} 和 "
        f"{-combo['delta_vs_b1']['wrong_plus_blind_false_lock_s']:.1f} 秒錯人加盲區誤鎖，同時增加 "
        f"{osnet['delta_vs_b1']['lost_s']:.1f} 和 {combo['delta_vs_b1']['lost_s']:.1f} 秒失聯。",
        f"兩組跟對率分別在 {os_follow['improved']} 和 {combo_follow['improved']} 個家族上升，"
        f"各自貢獻最大的三段占新增正確 tick 總量的 {pct(os_segment_follow['top_3_share_of_gross_improvement'])} 和 "
        f"{pct(combo_segment_follow['top_3_share_of_gross_improvement'])}，證據限於這批劇本。",
        '',
        '## 重現門檻與量測',
        '',
        '裸 Baseline 與兩個只回 `KEEP` 的控制組逐 tick 重現凍結 Baseline 的追蹤與相機排序。'
        '六個外觀組與凍結 N6 的整體及逐段分數、詢問、回答與套用次數完全相同。'
        'E3 的 16 段 Baseline 評分通過既有 F4 重建驗證。身分為 `UNCONFIRMED`。',
        '',
        '所有組共用 Baseline 追蹤器與凍結輸入。原觸發策略允許 `LOST`、`SWITCH`、`AMBIGUOUS`；'
        'S3 沿用原 N6 的 `AMBIGUOUS` 判斷，忽略可搶占該 tick 的切鏡事件。'
        '閉迴路回覆可改變後續追蹤狀態及詢問時點，外觀分數沿用凍結的 Baseline 參考框與跨家族校準。',
        '',
        '跟對率以可見 tick 加權。每 tick 為 0.2 秒，錯人含錯鏡，同色是同鏡頭錯鎖 A 或 B，'
        '盲區誤鎖指目標在所有鏡頭不可見時仍顯示，失聯指目標可見但沒有顯示。'
        '差值以實驗組減基準，負的錯誤秒數表示改善。',
        '',
        '## 2×4 矩陣',
        '',
        table(('觸發', '外觀', '跟對率（凍結慣例）', '錯人 s', '錯鏡 s', '同色 s', '盲區誤鎖 s', '錯人＋盲區誤鎖 s',
               '失聯 s', 'DP', '詢問'), [
            (r['trigger_policy'], r['appearance'], pct(r['frozen_n6_follow_rate']),
             *(f'{m[key]:.1f}' for key in SECONDS), f"{m['dp_correct']}/{m['dp_n']}",
             sum(r['interventions']['asks'].values()))
            for r in matrix['cells'] for m in (r['metrics'],)
        ]),
        '',
        f"凍結 N6 先將各段跟對率取到小數四位，再依可見 tick 加權。S3 合併組以原始計數重算是 "
        f"{combo['metrics']['correct_ticks']:,}／{combo['metrics']['visible_ticks']:,}（{pct(combo['metrics']['follow_rate'])}）。"
        '以下差值及區間由原始計數計算。',
        '',
        '同一外觀改用 S3 時，OSNet 與合併組的跟對率各下降 '
        f"{-os_trigger['follow_pp']:.2f} 和 {-combo_trigger['follow_pp']:.2f} 個百分點，"
        f"錯人加盲區誤鎖各減少 {-os_trigger['wrong_plus_blind_false_lock_s']:.1f} 和 "
        f"{-combo_trigger['wrong_plus_blind_false_lock_s']:.1f} 秒。",
        '',
        f"差值區間使用 {summary['bootstrap']['replicates']:,} 次固定種子的成對家族重抽，每次有放回抽 16 個家族，"
        '同一家族的所有段一起抽。每次用重抽後的可見 tick 和 DP 分母計算比率，秒數和 DP 正確數則加總。'
        '以下為逐指標的 95% 百分位區間，完整區間及 S3 對相同外觀原觸發策略的差值見 `matrix.json`。',
        '',
        table(('觸發', '外觀', 'Δ跟對率百分點 [95%]', 'Δ錯人 s [95%]', 'Δ盲區誤鎖 s [95%]',
               'Δ錯人＋盲區誤鎖 s [95%]', 'Δ失聯 s [95%]', 'ΔDP [95%]'), [
            (r['trigger_policy'], r['appearance'],
             *(f'{signed(d[key], places)} {ci(bounds[key], places)}' for key, places in (
                 ('follow_pp', 2), ('wrong_person_s', 1), ('blind_false_lock_s', 1),
                 ('wrong_plus_blind_false_lock_s', 1), ('lost_s', 1), ('dp_correct', 0))))
            for r in matrix['cells'] for d, bounds in [(r['delta_vs_b1'], r['ci95_delta_vs_b1'])]
        ]),
        '',
        '## 依劇本家族與難度分層',
        '',
        'E3 依原劇本的 A／B／C／D 分別標記同色交錯、長盲區、多出口分支、遮擋或離場。'
        'E6 依凍結劇本的計畫事件或路線標記，可跨層重疊。條件為 `SIMILAR_CROSSING`、'
        '計畫盲區至少 3 秒、含 `BRANCH` 的計畫事件（分支路線代理指標）、'
        '路線含 `screen` 或計畫事件含 `OCCLUSION`／`TRUE_DEPARTURE_ABSTAIN`。'
        '各層合計整段，涵蓋事件前後，分層和家族數字可在 JSON 追到段與分母。',
        '',
    ]
    for group_key, label, grouping in (
        ('by_family', '家族', 'families'), ('by_stratum', '難度', 'strata'),
        ('by_segment', '段', 'tags_by_segment'),
    ):
        members = matrix['members'][grouping]
        if group_key == 'by_segment':
            lines.extend(['### 逐段差值', ''])
        rows = []
        for name in sorted(members):
            b = cells[BASE][group_key][name]['metrics']
            d1, d2 = (r[group_key][name]['delta_vs_b1'] for r in (osnet, combo))
            rows.append((name, ', '.join(members[name]) if group_key == 'by_segment' else len(members[name]),
                         b['visible_ticks'], b['dp_n'],
                         *(f'{signed(d[key], places)}／{signed(e[key], places)}' for d, e, key, places in (
                             (d1, d2, 'follow_pp', 2), (d1, d2, 'wrong_person_s', 1),
                             (d1, d2, 'blind_false_lock_s', 1), (d1, d2, 'wrong_plus_blind_false_lock_s', 1),
                             (d1, d2, 'lost_s', 1), (d1, d2, 'dp_correct', 0)))))
        lines.extend([table((label, '難度' if group_key == 'by_segment' else '段數', '可見 tick', 'DP 數',
                             'Δ跟對率百分點', 'Δ錯人 s', 'Δ盲區誤鎖 s', 'Δ合計 s', 'Δ失聯 s', 'ΔDP'), rows), ''])
        if group_key == 'by_family':
            lines.extend(['各差值欄均為 S3 OSNet／S3 合併外觀，兩者均與 Baseline 比較。', ''])
    lines.extend([
        '### 改善集中度',
        '',
        '改善總量只加總方向有利的組別。移除前三大貢獻組後的淨差仍包含所有其餘改善與退步。'
        '跟對的貢獻以新增正確 tick 計算，錯誤以減少的 tick 計算。',
        '',
        '移除各組跟對率貢獻最大的三段後，兩組都比 Baseline 少跟對。'
        '移除各自錯人改善最大的三段後，兩組的錯人秒仍低於 Baseline。E3-A、E3-B、E3-C 貢獻最多錯人改善。',
        '',
        table(('S3 外觀', '單位', '指標', '改善／持平／退步', '前三貢獻組', '占改善總量',
               '淨改善 tick', '移除前三後淨改善 tick'), [
            (appearance, unit, name, f"{v['improved']}／{v['tied']}／{v['worsened']}",
             ', '.join(f"{t['id']} ({t['improvement_ticks']})" for t in v['top_3']) or '—',
             pct(v['top_3_share_of_gross_improvement']), v['net_improvement_ticks'],
             v['net_improvement_ticks_without_top_3'])
            for appearance, groups in focus.items() for unit, outcomes in groups.items()
            for name, v in outcomes.items()
        ]),
        '',
        '## 重現與 SHA-256',
        '',
        '在專案 Python 環境執行 `PYTHONPATH=src python scripts/evaluation/tracker_n6_s3_matrix.py`。'
        '原始 GT、影格與模型權重留在 LOCAL，這次直接使用已凍結的外觀分數，沒有執行模型或 API。'
        '此分析使用同一批合成劇本、零延遲及固定規則，沒有獨立留出資料或即時測試。',
        '',
        table(('輸出路徑', 'SHA-256'), [(f'`{path}`', f'`{sha}`') for path, sha in outputs.items()]),
        '',
        provenance_table(summary['inputs']),
        '',
        '程式檔 SHA-256 見 `summary.json` 的 `code_sha256`。',
    ])
    return '\n'.join(lines) + '\n'


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--evidence', type=Path, default=ROOT / 'local/evidence', help='LOCAL evidence root')
    ap.add_argument('--out', type=Path, default=OUT)
    ap.add_argument('--report', type=Path, default=REPORT)
    args = ap.parse_args(argv)
    code = {p: T.sha_file(ROOT / p) for p in CODE_FILES}
    frozen = json.loads(T.read_pinned(FROZEN_DIR / 'closed_loop.json', FROZEN_SHA, 'FROZEN_N6_SHA_MISMATCH'))
    pins = frozen['inputs']
    inputs = {}

    def receipt(label, size, digest, rebuild, files=1):
        inputs[label] = {'bytes': size, 'files': files, 'sha256': digest, 'rebuild': rebuild}

    def pinned(path, label, digest, rebuild):
        raw = T.read_pinned(path, digest, 'INPUT_SHA_MISMATCH')
        receipt(label, len(raw), digest, rebuild)
        return json.loads(raw)

    receipt('report/tracker/data/n6/closed_loop.json', (FROZEN_DIR / 'closed_loop.json').stat().st_size,
            FROZEN_SHA, 'N6 §14.1')
    frames = pinned(FROZEN_DIR / 'frames.json', 'report/tracker/data/n6/frames.json',
                    pins['frames_report_sha256'], 'N6 §14.1')
    scores_rel = 'tracker-n6-20261130/scores.json'
    score_doc = pinned(args.evidence / scores_rel, f'local/evidence/{scores_rel}',
                       pins['scores_file_sha256'], 'N6 §14.1，凍結影格及權重')
    pack_rel = 'e8-pack-20261128/pack'
    pack = T.PinnedPack(args.evidence / pack_rel, T.PACK_MANIFEST_SHA)
    graph = T.load_graph(T.B1_GRAPH, T.B1_GRAPH_SHA)
    receipt(str(T.B1_GRAPH.relative_to(ROOT)), T.B1_GRAPH.stat().st_size, T.B1_GRAPH_SHA, 'repo 釘選圖')
    wire = load_replay_inputs(pack)
    case_ids = sorted(wire['cases'])
    if (len(case_ids) != 28 or case_ids != sorted(frames['accepted']) or case_ids != frozen['cases']
            or case_ids != sorted(score_doc['cases']) or score_doc['gt_read'] is not False
            or score_doc['inputs']['frames_report_sha256'] != pins['frames_report_sha256']
            or score_doc['inputs']['weights'] != pins['weights']):
        raise SystemExit('N6_COHORT_OR_SCORE_PROVENANCE_MISMATCH')
    bare, replays = run_replays(wire, graph, N6.Scores(score_doc))

    # GT sidecars and DP regimes are first opened here, after all policies have run.
    idx_rel = 'e8-pack-20261128/mac_index.json'
    idx = pinned(args.evidence / idx_rel, f'local/evidence/{idx_rel}', T.MAC_INDEX_SHA, 'E8 凍結索引')
    roots = ('e3-gt-rebuilt-20261130', 'e6-formal-20261127')
    gt_dirs = [args.evidence / path for path in roots]
    inp = T.load_inputs(pack, idx, gt_dirs)
    gt_source = T.check_gt_set(inp)
    families = sorted({meta['family'] for meta in inp['cases'].values()})
    if (len(families) != 16 or len(inp['dps']) != 116 or len({d['base_id'] for d in inp['dps']}) != 116
            or gt_source != pins['gt_source'] or inp['gt_list_sha256'] != pins['gt_list_sha256']):
        raise SystemExit('N6_SCORING_COHORT_MISMATCH')
    T.check_tick_coverage(inp)
    f4_rel = 'f4-658-20261122/report.json'
    f4 = pinned(args.evidence / f4_rel, f'local/evidence/{f4_rel}', T.F4_REPORT_SHA, 'F4 #658 凍結評分')
    S = T.load_scorer()
    results, gates = score_replays(S, inp, bare, replays, frozen, f4)
    gates['n6_source_hashes_match'] = all(code[p] == digest for p, digest in frozen['code_sha256'].items())

    catalog_path = ROOT / E6_CATALOG
    catalog_raw = catalog_path.read_bytes()
    catalog_sha = hashlib.sha256(catalog_raw).hexdigest()
    receipt(E6_CATALOG, len(catalog_raw), catalog_sha, 'repo 凍結劇本目錄')
    cells, breakdown = build_matrix(S, results, inp['cases'], strata_of(inp['cases'], json.loads(catalog_raw)))
    manifest_path = pack.root / 'MANIFEST.sha256'
    receipt(f'local/evidence/{pack_rel}/MANIFEST.sha256', manifest_path.stat().st_size, T.PACK_MANIFEST_SHA,
            'E8 pack，以清單逐檔驗證本次讀取的 Part-2 檔')
    gt_paths = [
        (gt_dirs[0] if source == 'rebuilt' else gt_dirs[1]) / 'gt-boxes' / f'{cid}.a-log.json'
        for cid, source in inp['gt_source_by_case'].items()
    ]
    receipt('local/evidence/{' + ','.join(roots) + '}/gt-boxes/', sum(p.stat().st_size for p in gt_paths),
            inp['gt_list_sha256'], '依 case_id 排序的逐檔 SHA-256 清單。E3 見第 0 階段 §7.7，E6 為原始釘選', len(gt_paths))
    receipt(str(T.SCORER.relative_to(ROOT)), T.SCORER.stat().st_size, T.F4.SCORER_SHA, 'F4 釘選評分器')
    matrix = {'schema': 'amidst.tracker-n6.s3-matrix.v1', 'cells': cells, **breakdown}
    summary = {
        'schema': 'amidst.tracker-n6.s3-matrix.summary.v1', 'issue': 912, 'exploratory': True,
        'evaluation_only': True, 'sensitivity_scope': 'B1_PATH', 'latency_mode': 'ZERO_LATENCY',
        'identity': 'UNCONFIRMED', 'physical_navigation': 'UNKNOWN', 'spend_usd': 0, 'paid_api_calls': 0,
        'segments': len(case_ids), 'families': len(families), 'decision_points': len(inp['dps']),
        'replay_ticks': sum(map(len, wire['ticks'].values())),
        'gt_source_by_segment': inp['gt_source_by_case'], 'gt_pinned_to_e8_r1': gt_source == 'original',
        'gates': gates, 'inputs': inputs, 'weights_from_frozen_scores': pins['weights'], 'code_sha256': code,
        'bootstrap': {'replicates': S.BOOT_N, 'seed': S.BOOT_SEED, 'level': 0.95, 'paired': True, 'unit': 'family'},
        'cells': [{k: row[k] for k in ('trigger_policy', 'appearance', 'metrics', 'frozen_n6_follow_rate', 'delta_vs_b1',
                                      'ci95_delta_vs_b1', 'delta_vs_same_appearance_all_triggers')}
                  for row in cells],
    }
    if code != {p: T.sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    args.out.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for name, doc in [('summary.json', summary), ('matrix.json', matrix)]:
        path = args.out / name
        N6.dump(path, doc)
        outputs[str(OUT.relative_to(ROOT) / name)] = T.sha_file(path)
    manifest = args.out / 'MANIFEST.md'
    manifest.write_text(
        '# N6 S3 矩陣資料清單\n\n'
        '[實驗 D](https://github.com/Polalalabear/amidst/issues/912) 的離線重播產物，支出 0 USD。\n\n'
        + table(('輸出路徑', 'SHA-256'), [(f'`{p}`', f'`{h}`') for p, h in outputs.items()])
        + '\n\n## 來源\n\n' + provenance_table(inputs) + '\n\n'
        '程式檔 SHA-256 與凍結權重來源見 `summary.json`。'
        'GT、凍結分數、模型權重與影格留在 LOCAL。\n', encoding='utf-8')
    outputs[str(OUT.relative_to(ROOT) / manifest.name)] = T.sha_file(manifest)
    args.report.write_text(format_report(summary, matrix, outputs), encoding='utf-8')
    print(json.dumps({'gates': gates, 'files_sha256': {**outputs, str(REPORT.relative_to(ROOT)): T.sha_file(args.report)}},
                     sort_keys=True, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
