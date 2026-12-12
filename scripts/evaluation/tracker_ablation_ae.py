"""#910: offline A0–A3 ablation and fixed-question N3-L counterfactuals (0 USD)."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import tracker_n1 as N
import tracker_n3 as N3
import tracker_n3_reid as L

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'report/tracker/data'
SCHEMA = 'amidst.tracker-ablation-ae.v1'
FROZEN = {
    'A0': ('n1', 'N1', '8463f180d9f869287a716c5f621b911063178a2c9325dcf08b8bce65195b9a03'),
    'A2': ('n3', 'N3', 'c472a723edd548a6d0337bfaa59fee518f57f45c28f734bb9961014e66edac08'),
    'A3': ('n3-l', 'N3-L', '8a705d56f8dbb523bb393946a453b717d42c9c8bd3c7653a9eee56484d7f89f6'),
}
OVERRIDES = ('agree', 'disagree', 'either_one')
INTERVENTIONS = {
    'without_all_overrides': frozenset(OVERRIDES),
    'without_discordant_overrides': frozenset({'disagree'}),
    'without_concordant_overrides': frozenset({'agree'}),
    'without_retained_local': frozenset({'retained'}),
}
STATE_MAP = {'WRONG_PERSON': 'WRONG', 'WRONG_CAMERA': 'WRONG', 'FALSE_LOCK': 'BLIND_FL'}
STATES = ('CORRECT', 'LOST', 'WRONG', 'MISLOCALIZED', 'BLIND_FL', 'BLIND_OK', 'BLIND_HOLD', 'GT_UNKNOWN')
HIGHLIGHTS = ('LOST->CORRECT', 'WRONG->CORRECT', 'WRONG->LOST', 'CORRECT->LOST',
              'CORRECT->WRONG', 'BLIND_FL->BLIND_OK')
COMPARISONS = (('A0', 'A1'), ('A1', 'A3'), ('A2', 'A3'), ('B1', 'A3'))
SECONDS = {'wrong_s': 'wrong', 'same_color_s': 'same_color', 'false_lock_s': 'false_lock',
           'lost_s': 'lost', 'wrong_plus_false_lock_s': 'wrong_plus_false_lock'}
METRICS = ('follow_rate', *SECONDS)


def replay_local_only(inp, reid):
    """The unmodified N3-L question trigger and local LR path with no cloud answers."""
    return L.run_all(inp, N3.NullSource(), reid)


def pair_group(query):
    if query.get('temp_status') != 'APPLIED':
        return None
    if query['status'] != 'ANSWERED':
        return 'retained'
    local, cloud = query['lr_temp'], query['lr']
    if local == 1.0 or cloud == 1.0:
        return 'either_one'
    return 'agree' if (local > 1.0) == (cloud > 1.0) else 'disagree'


def evidence_schedule(queries, removed):
    """A3 evidence keyed by question tick, with only the selected channel removed."""
    at = defaultdict(list)
    for q in queries:
        group = pair_group(q)
        tick, members = q['t_e'], tuple(q['members'])
        if group is not None and not (group == 'retained' and 'retained' in removed):
            at[tick].append({'t_e': tick, 'members': members, 'lr': q['lr_temp'], 't_a': tick, 'temp': True})
        if q['status'] == 'ANSWERED' and group not in removed:
            at[tick].append({'t_e': tick, 'members': members, 'lr': q['lr'], 't_a': q['t_a']})
    return dict(at)


class FixedQuestions(L.N3LTracker):
    """Reuse N3-L updates, replacing only its online question selection with A3's schedule."""

    def __init__(self, case_id, cameras, graph, b1, schedule):
        super().__init__(case_id, cameras, graph, N.first_acquire(b1), N3.A.reference_of(b1), N3.NullSource())
        self.schedule = schedule

    def _ask(self, tick, obs, asc, had, dets, last_tick):
        now = []
        for item in self.schedule.get(tick, ()):
            arrival = item['t_a']
            if arrival == tick:
                now.append(item)
            else:
                self.pending.setdefault(arrival, []).append(item)
        return now


def replay_fixed(inp, a3, removed=frozenset()):
    result = {}
    for cid, meta in sorted(inp['cases'].items()):
        queries = a3[cid]['log']['queries']
        tracker = FixedQuestions(cid, meta['cameras'], inp['graph'], inp['b1'][cid],
                                 evidence_schedule(queries, removed))
        rows, beliefs = [], []
        frames = inp['ticks'][cid]
        last_tick = frames[-1]['tick'] if frames else -1
        for frame in frames:
            row, belief = tracker.step3(frame['tick'], frame['cands'], frame['dets'], last_tick)
            rows.append(row)
            beliefs.append(belief)
        if tracker.pending or tracker.log['lr_unmatched'] or tracker.log['temp_unmatched']:
            raise SystemExit(f'FIXED_QUESTION_EVIDENCE_UNMATCHED {cid}')
        result[cid] = {'rows': rows, 'beliefs': beliefs}
    return result


def rows_of(result):
    return {cid: d['rows'] for cid, d in result.items()}


def check_inference(inp, arm, result, local=False):
    gates = N3.format_gates(inp, result)
    failures = {**gates, 'A14_failures': L.check_a14(result, False) if local else []}
    if any(failures.values()):
        raise SystemExit(f'INFERENCE_GATE_FAILED {arm}: {failures}')


def check_frozen_metrics(arm, actual, frozen):
    fields = ('totals', 'per_case', 'per_family', 'ticks', 'seconds')
    if arm != 'B1':
        fields += ('per_case_ticks', 'verdict')
    bad = [field for field in fields if actual[field] != frozen[field]]
    if bad:
        raise SystemExit(f'FROZEN_METRICS_DIFFER {arm}: {", ".join(bad)}')


def check_frozen_rows(T, arm, result, report_sha):
    folder, name, _ = FROZEN[arm]
    report = json.loads(T.read_pinned(DATA / folder / 'arms_report.json', report_sha, f'ARMS_REPORT_PIN_MISMATCH {arm}'))
    expected = report['arms'][name]['cases']
    schema = N3.SCHEMA if arm == 'A2' else L.SCHEMA
    actual = {cid: N.sha_bytes(N.dump_bytes({'schema': schema, 'case_id': cid, 'arm': name,
                                            'identity': 'UNCONFIRMED', 'rows': doc['rows']}))
              for cid, doc in result.items()}
    if actual != {cid: meta['sha256'] for cid, meta in expected.items()}:
        raise SystemExit(f'FROZEN_ROW_HASHES_DIFFER {arm}')


def score_arm(S, T, inp, rows, regimes, b1_ticks=None):
    import tracker_n1_eval as N1E
    import tracker_n6_eval as E6

    if rows.keys() != inp['b1'].keys() or any(
        [r['tick'] for r in rows[c]] != [r['tick'] for r in inp['b1'][c]] for c in rows
    ):
        raise SystemExit('SCORE_ROW_TICKS_DIFFER')
    score = T.score_group(S, inp, rows, regimes)
    for cid, case_rows in rows.items():
        if score['classes'][cid].keys() != {row['tick'] for row in case_rows}:
            raise SystemExit(f'SCORE_CLASS_TICKS_DIFFER {cid}')
    counts = E6.error_counts(S, inp, rows, score['classes'])
    total = counts['total']
    doc = {key: score[key] for key in ('totals', 'per_case', 'per_family')}
    doc.update(ticks=total, per_case_ticks=counts['per_case'],
               seconds={**E6.seconds_of(total),
                        'wrong_plus_false_lock_s': T.seconds(total['wrong'] + total['false_lock'])})
    if b1_ticks is not None:
        doc['verdict'] = N1E.verdict(total, b1_ticks)
    return doc, score['classes']


def transition_matrix(before, after, tick_s):
    if before.keys() != after.keys():
        raise ValueError('TRANSITION_CASES_DIFFER')
    matrix = {state: dict.fromkeys(STATES, 0) for state in STATES}
    per_case = {}
    for cid, ticks in sorted(before.items()):
        if ticks.keys() != after[cid].keys():
            raise ValueError(f'TRANSITION_TICKS_DIFFER {cid}')
        pairs = Counter()
        for tick, a in ticks.items():
            b = after[cid][tick]
            pairs[STATE_MAP.get(a, a), STATE_MAP.get(b, b)] += 1
        for (a, b), count in pairs.items():
            matrix[a][b] += count
        per_case[cid] = {f'{a}->{b}': count for (a, b), count in sorted(pairs.items())}
    highlighted = {k: matrix[a][b] for k in HIGHLIGHTS for a, b in (k.split('->'),)}
    return {'ticks': sum(sum(row.values()) for row in matrix.values()), 'matrix_ticks': matrix,
            'highlight_ticks': highlighted, 'highlight_seconds': {k: round(v * tick_s, 1) for k, v in highlighted.items()},
            'per_case_nonzero_ticks': per_case}


def paired_delta(S, cases, before, after, tick_s, *, bootstrap=False):
    families = defaultdict(Counter)
    for cid, meta in sorted(cases.items()):
        b, a = before[cid], after[cid]
        if a['visible'] != b['visible']:
            raise ValueError(f'VISIBLE_TICKS_DIFFER {cid}')
        counts = families[meta['family']]
        counts['visible'] += b['visible']
        for key in ('correct', 'wrong', 'same_color', 'false_lock', 'lost'):
            counts[key] += a[key] - b[key]

    def rate(draw):
        visible = sum(c['visible'] for c in draw)
        return sum(c['correct'] for c in draw) / visible if visible else None

    def error_s(draw, key):
        if key == 'wrong_plus_false_lock':
            return sum(c['wrong'] + c['false_lock'] for c in draw) * tick_s
        return sum(c[key] for c in draw) * tick_s

    stats = {'follow_rate': rate}
    for metric, key in SECONDS.items():
        stats[metric] = lambda draw, key=key: error_s(draw, key)
    result = {}
    for metric, stat in stats.items():
        places = 6 if metric == 'follow_rate' else 1
        point = stat(families.values())
        result[metric] = {'point': None if point is None else round(point, places)}
        if bootstrap:
            ci = S.cluster_bootstrap(families, stat)
            result[metric]['ci95'] = None if ci is None else [round(x, places) for x in ci]
    result['correct_ticks'] = sum(c['correct'] for c in families.values())
    return result


def scoring_inputs(args):
    import tracker_stage0 as T

    S = T.load_scorer()
    idx = json.loads(T.read_pinned(args.mac_index, T.MAC_INDEX_SHA, 'MAC_INDEX_PIN_MISMATCH'))
    inp = T.load_inputs(T.PinnedPack(args.pack, T.PACK_MANIFEST_SHA), idx, args.gt_dir)
    if T.check_gt_set(inp) != 'rebuilt':
        raise SystemExit('ISSUE_910_REQUIRES_FROZEN_REBUILT_GT_SET')
    T.check_tick_coverage(inp)
    return S, T, inp, T.regimes(inp)


def run(args):
    # Inference receives only the pinned detection pack, frozen Baseline, Re-ID scores and cached replies.
    pack = N.Pack(args.pack)
    inp = N.load(pack)
    cache = N3.CacheSource(args.n5_run)
    reid = L.ReidScores(args.reid)
    S, T, scoring, regimes = scoring_inputs(args)
    if T.sha_file(N.B1_GRAPH) != T.B1_GRAPH_SHA:
        raise SystemExit('FROZEN_B1_GRAPH_DIFFERS')
    frozen = {a: json.loads(T.read_pinned(DATA / folder / 'entry_b.json', sha, f'ENTRY_B_PIN_MISMATCH {a}'))
              for a, (folder, _, sha) in FROZEN.items()}
    sources = frozen['A3']['inputs']
    if cache.sha256 != sources['n5_cache_sha256'] or reid.sha256 != sources['reid_sha256']:
        raise SystemExit('FROZEN_N5_OR_REID_INPUT_DIFFERS')
    n_families = len({m['family'] for m in inp['cases'].values()})
    if len(inp['cases']) != 28 or n_families != 16:
        raise SystemExit('FROZEN_CASE_OR_FAMILY_COUNT_DIFFERS')

    b1, b1_classes = score_arm(S, T, scoring, scoring['b1'], regimes)
    for doc in frozen.values():
        check_frozen_metrics('B1', b1, doc['b1'])
    f4 = json.loads(T.read_pinned(args.f4_report, T.F4_REPORT_SHA, 'F4_REPORT_PIN_MISMATCH'))
    matched, bad = T.f4_case_differences(b1['per_case'], f4)
    if bad or matched != 16:
        raise SystemExit(f'F4_REBUILT_B1_DIFFERS {matched}: {bad}')

    refs = {'A0': N.run_all(inp), 'A2': N3.run_all(inp, cache), 'A3': L.run_all(inp, cache, reid)}
    scored, classes = {'B1': b1}, {'B1': b1_classes}
    for arm, raw in refs.items():
        if arm != 'A0':
            check_inference(inp, arm, raw, local=arm == 'A3')
            check_frozen_rows(T, arm, raw, frozen[arm]['inputs']['arms_report_sha256'])
        scored[arm], classes[arm] = score_arm(S, T, scoring, rows_of(raw), regimes, b1['ticks'])
        check_frozen_metrics(arm, scored[arm], frozen[arm]['main'][FROZEN[arm][1]])
    print('Frozen metrics reproduced for Baseline, A0, A2 and A3 on 28 segments.', flush=True)
    a3 = refs['A3']
    counts = L.temp_counts(a3)
    if counts != frozen['A3']['temp']['N3-L']:
        raise SystemExit('FROZEN_OVERRIDE_COUNTS_DIFFER')
    group_counts = Counter(pair_group(q) for d in a3.values() for q in d['log']['queries']
                           if q.get('temp_status') == 'APPLIED')
    expected_groups = Counter({k: counts[k] for k in OVERRIDES})
    expected_groups['retained'] = sum(counts['kept_by_cloud_status'].values())
    if group_counts != expected_groups:
        raise SystemExit('OVERRIDE_SCHEDULE_COUNTS_DIFFER')

    a1 = replay_local_only(inp, reid)
    check_inference(inp, 'A1', a1, local=True)
    a1_queries = N3.query_counts(a1)
    if a1_queries['cache_hits'] or any(d['log']['accepted'] for d in a1.values()):
        raise SystemExit('A1_USED_CLOUD')
    scored['A1'], classes['A1'] = score_arm(S, T, scoring, rows_of(a1), regimes, b1['ticks'])
    fixed = replay_fixed(inp, a3)
    if any(N.dump_bytes(d) != N.dump_bytes({k: a3[cid][k] for k in d}) for cid, d in fixed.items()):
        raise SystemExit('FIXED_SCHEDULE_DID_NOT_REPRODUCE_A3')

    contrasts, matrices = {}, {}
    for before, after in COMPARISONS:
        name = f'{after}-{before}'
        contrasts[name] = paired_delta(S, inp['cases'], scored[before]['per_case_ticks'], scored[after]['per_case_ticks'],
                                       T.TICK_S, bootstrap=name in ('A1-A0', 'A3-A1'))
        matrices[name] = transition_matrix(classes[before], classes[after], T.TICK_S)
    overrides = {}
    for name, removed in INTERVENTIONS.items():
        replay = replay_fixed(inp, a3, removed)
        base, base_classes = score_arm(S, T, scoring, rows_of(replay), regimes)
        overrides[name] = {
            'removed_pairs': sum(group_counts[g] for g in removed),
            'counterfactual_totals': base['totals'], 'counterfactual_seconds': base['seconds'],
            'A3_minus_counterfactual': paired_delta(S, inp['cases'], base['per_case_ticks'],
                                                   scored['A3']['per_case_ticks'], T.TICK_S),
            'transitions_to_A3': transition_matrix(base_classes, classes['A3'], T.TICK_S),
        }
        print(f"{name}: {overrides[name]['removed_pairs']} pairs", flush=True)
    receipts = {arm: {cid: N.sha_bytes(N.dump_bytes(d['rows'])) for cid, d in result.items()}
                for arm, result in {**refs, 'A1': a1}.items()}
    return {
        'schema': SCHEMA, 'issue': 910, 'exploratory': True, 'identity': 'UNCONFIRMED',
        'paid_calls': 0, 'spend_usd': 0, 'segments': len(inp['cases']), 'families': n_families, 'tick_seconds': T.TICK_S,
        'bootstrap': {'unit': 'family', 'replicates': S.BOOT_N, 'seed': S.BOOT_SEED, 'level': 0.95},
        'gates': {'frozen_metric_cases': {arm: len(inp['cases']) for arm in ('B1', *FROZEN)},
                  'frozen_row_hash_cases': dict.fromkeys(('A2', 'A3'), len(inp['cases'])),
                  'rebuilt_e3_b1_f4_cases': matched, 'fixed_question_rows_and_beliefs_cases': len(fixed)},
        'inputs': {
            **{k: sources[k] for k in ('pack_manifest_sha256', 'mac_index_sha256', 'gt_list_sha256', 'scorer_sha256',
                                       'n5_cache_sha256', 'reid_sha256')},
            'gt_source_by_case': scoring['gt_source_by_case'], 'gt_file_sha256_by_case': scoring['gt_sha256'],
            'gt_pinned_to_e8_r1': False,
            'f4_report_sha256': T.F4_REPORT_SHA, 'b1_graph_sha256': T.B1_GRAPH_SHA,
            'frozen_entry_b_sha256': {f'report/tracker/data/{v[0]}/entry_b.json': v[2] for v in FROZEN.values()},
            'frozen_arms_report_sha256': {f'report/tracker/data/{FROZEN[arm][0]}/arms_report.json':
                                          frozen[arm]['inputs']['arms_report_sha256'] for arm in ('A2', 'A3')},
        },
        'code_sha256': {k: T.sha_file(ROOT / k) for k in sorted(set(
            ('scripts/evaluation/tracker_ablation_ae.py', 'scripts/evaluation/tracker_n1_eval.py',
             'scripts/evaluation/tracker_n6_eval.py') + L.CODE_FILES + T.CODE_FILES))},
        'rows_sha256_by_case': receipts, 'arms': scored, 'contrasts': contrasts, 'transitions': matrices,
        'A1_questions': a1_queries, 'A1_temp_counts': L.temp_counts(a1),
        'A3_temp_counts': counts, 'override_interventions': overrides,
    }


def compact(entry):
    return {
        **{key: entry[key] for key in ('schema', 'issue', 'exploratory', 'paid_calls', 'spend_usd', 'segments', 'families',
                                      'tick_seconds', 'bootstrap', 'gates', 'inputs', 'contrasts', 'A3_temp_counts')},
        'arms': {a: {k: d[k] for k in ('totals', 'seconds', 'ticks', 'verdict') if k in d}
                 for a, d in entry['arms'].items()},
        'transitions': {a: {k: d[k] for k in ('ticks', 'highlight_ticks', 'highlight_seconds')}
                        for a, d in entry['transitions'].items()},
        'override_interventions': {a: {k: v for k, v in d.items() if k != 'transitions_to_A3'}
                                   for a, d in entry['override_interventions'].items()},
    }


def write_reports(args, entry, hashes):
    inp = entry['inputs']
    lines = ['# #910 資料清單', '', '本次離線重播使用既有推論輸入與評分檔，新增付費呼叫 0 次。', '',
             '| 結果檔 | SHA-256 |', '| --- | --- |']
    lines.extend(f'| `{name}` | `{sha}` |' for name, sha in hashes.items())
    lines.extend(['', '| 輸入或參照 | SHA-256 |', '| --- | --- |'])
    files = {
        args.pack / 'MANIFEST.sha256': inp['pack_manifest_sha256'],
        args.mac_index: inp['mac_index_sha256'],
        args.f4_report: inp['f4_report_sha256'],
        args.reid: inp['reid_sha256'],
        **{args.n5_run / name: sha for name, sha in inp['n5_cache_sha256'].items()},
        **{Path(path): sha for path, sha in inp['frozen_entry_b_sha256'].items()},
        **{Path(path): sha for path, sha in inp['frozen_arms_report_sha256'].items()},
        Path('configs/q1q5/graphs/r004/camera_graph_v3.json'): inp['b1_graph_sha256'],
        Path('src/amidst/evaluation/e3_scoring.py'): inp['scorer_sha256'],
    }
    for path, sha in files.items():
        relative = path.absolute()
        label = relative.relative_to(ROOT).as_posix() if relative.is_relative_to(ROOT) else path.name
        lines.append(f'| `{label}` | `{sha}` |')
    lines.extend([
        f"| 按段排序的 28 筆 GT 檔案雜湊清單 | `{inp['gt_list_sha256']}` |",
        '', 'N5 回答檔是歷史付費產物，重現本報告需沿用同一快取。其餘結果可用報告中的命令重產。',
        '逐段 rows 的雜湊與程式雜湊見 `entry_b.json`。逐 tick rows、GT 與影像資料留在 LOCAL。',
    ])
    manifest = ('\n'.join(lines) + '\n').encode()
    (args.out / 'MANIFEST.md').write_bytes(manifest)
    if args.doc is not None:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(render_report(entry, {**hashes, 'MANIFEST.md': N.sha_bytes(manifest)}), encoding='utf-8')


def render_report(entry, hashes):
    arms, contrasts = entry['arms'], entry['contrasts']
    overrides = entry['override_interventions']

    def follow(arm):
        counts = arms[arm]['ticks']
        return f"{counts['correct'] / counts['visible']:.2%}"

    def effect(key, which):
        delta = overrides[which]['A3_minus_counterfactual'][key]
        return delta if key == 'correct_ticks' else delta['point']

    local = contrasts['A1-A0']['follow_rate']
    cloud = contrasts['A3-A1']['follow_rate']
    lines = [
        '# #910 Experiment A＋E：雲端 Agent 與本機 Re-ID 消融', '',
        '凍結門禁通過，A0（N1）、A2（N3）、A3（N3-L）在同一批 28 段重現原有指標。',
        f"本機 Re-ID 單獨使用時，跟對率從 {follow('A0')} 變成 {follow('A1')}，"
        f"差 {local['point'] * 100:+.2f} 個百分點（16 家族 95% CI {local['ci95'][0] * 100:+.2f} 至 "
        f"{local['ci95'][1] * 100:+.2f}）。",
        f"在本機 Re-ID 上加回快取雲端 Agent 時，跟對率變成 {follow('A3')}，"
        f"差 {cloud['point'] * 100:+.2f} 個百分點（95% CI {cloud['ci95'][0] * 100:+.2f} 至 "
        f"{cloud['ci95'][1] * 100:+.2f}），錯人與盲區誤鎖合計變動 "
        f"{contrasts['A3-A1']['wrong_plus_false_lock_s']['point']:+.1f} 秒。",
        f"固定 A3 發問後，867 筆雲端覆寫的整體結果是跟對 tick 淨變動 "
        f"{effect('correct_ticks', 'without_all_overrides'):+d}，203 筆方向相反的覆寫為 "
        f"{effect('correct_ticks', 'without_discordant_overrides'):+d}，508 筆永久保留的本機證據為 "
        f"{effect('correct_ticks', 'without_retained_local'):+d}。",
        '這是重用 28 段的探索性離線結果，其中 16 段 E3 使用重建 GT，12 段 E6 使用原 GT，新增費用為 0 USD。',
        '', '## 分析規格', '',
        '依 [#910](https://github.com/Polalalabear/amidst/issues/910) 在取得 A1 結果前固定四組與比較方向。'
        'A1 以空快取來源執行原 N3-L，沿用發問條件、代表框、凍結 OSNet-AIN 本機分數、LR 截斷與即時更新。'
        'A1 與 A3 的後續信念不同，因此符合相同條件所產生的發問可以不同。A2 與 A3 使用凍結 N5 回答與歷史延遲。',
        '',
        '推論使用凍結偵測、Baseline 起始線索與既有觀測證據。GT 只供評分、覆蓋檢查與凍結門禁。'
        '以每 tick 0.2 秒計，跟對率為跟對 tick 除以可見 tick。沿用既有 C1–C5 口徑，'
        '錯人秒合併 `WRONG_PERSON` 與 `WRONG_CAMERA`，同色秒沿用同鏡頭 A/B 人物分類。'
        '配對差值以整個家族重抽，保留家族內所有段落。使用 e3_scoring 的種子 660 與 2,000 次重抽，'
        '報告 95% 百分位區間，無多重比較校正。E3 重建 GT 清單與 E8 r1 原 GT 雜湊不同，'
        '重建部分的 Baseline 分數在 16 段逐段通過 F4 門禁。身分一律為 `UNCONFIRMED`。',
        '', '## A 組結果', '',
        '| 組別 | 跟對／可見 tick | 跟對率 | 錯人 s | 同色 s | 盲區誤鎖 s | 失聯 s | C1／C2／C3／C4／C5 | 判定 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |',
    ]
    for arm, label in [('B1', 'Baseline'), ('A0', 'A0 N1'), ('A1', 'A1 本機'), ('A2', 'A2 N3'), ('A3', 'A3 N3-L')]:
        d = arms[arm]
        verdict = d.get('verdict', {})
        flags = '／'.join('✓' if v else '✗' for k, v in verdict.items() if k[:2] in ('C1', 'C2', 'C3', 'C4', 'C5'))
        values = ' | '.join(f"{d['seconds'][k]:.1f}" for k in ('wrong_s', 'same_color_s', 'false_lock_s', 'lost_s'))
        lines.append(f"| {label} | {d['ticks']['correct']}/{d['ticks']['visible']} | {follow(arm)} | {values} | "
                     f"{flags or '—'} | {verdict.get('verdict', '—')} |")
    lines.extend(['', '| 配對差值 | A1−A0（95% CI） | A3−A1（95% CI） |', '| --- | ---: | ---: |'])
    for key, label in zip(METRICS, ('跟對率百分點', '錯人 s', '同色 s', '盲區誤鎖 s', '失聯 s', '錯人＋盲區誤鎖 s')):
        cells = []
        scale, places = (100, 2) if key == 'follow_rate' else (1, 1)
        for name in ('A1-A0', 'A3-A1'):
            delta = contrasts[name][key]
            point, (lo, hi) = delta['point'], delta['ci95']
            cells.append(f'{point * scale:+.{places}f} [{lo * scale:+.{places}f}, {hi * scale:+.{places}f}]')
        lines.append(f"| {label} | {' | '.join(cells)} |")
    lines.extend([
        '', '## E 組逐 tick 轉換', '',
        '以同段同 tick 對齊，列出每個比較的六個指定轉換。完整矩陣含未轉換、其他狀態和逐段計數，見 `entry_b.json`。',
        '', '| 起點 → 終點 | A0 → A1 | A1 → A3 | A2 → A3 | Baseline → A3 |',
        '| --- | ---: | ---: | ---: | ---: |',
    ])
    for key in HIGHLIGHTS:
        cells = [str(entry['transitions'][f'{a}-{b}']['highlight_ticks'][key]) for b, a in COMPARISONS]
        lines.append(f"| {key.replace('->', ' → ')} | {' | '.join(cells)} |")
    kept = entry['A3_temp_counts']['kept_by_cloud_status']
    lines.extend([
        '', '## E 組證據覆寫', '',
        '配對鍵為段落、發問 tick 與成員集合。兩個 LR 同在 1 的一側為方向相同，'
        '分居 1 兩側為方向相反。保留組含 '
        f"{kept['NOT_CACHED']} 筆未命中快取與 {kept['ARRIVES_AFTER_END']} 筆在段末後才抵達的回答。",
        '先用原發問表重播，28 段逐 tick 輸出與信念皆逐位元符合 A3。移除覆寫後，原本機 LR 繼續生效。'
        '移除保留組後，該組的本機 LR 從發問時起不施加。其餘證據沿用原時序。',
        '表中為 A3 減去對應的反事實，衡量一整組證據對整段的淨影響。各組可透過回溯和後續信念互相影響，'
        '因此個別組別的差值無法相加成整體差值。',
        '', '| A3 中保留的證據組 | 配對數 | 跟對 tick 差 | 跟對率百分點差 | 錯人 s 差 | 同色 s 差 | 盲區誤鎖 s 差 | 失聯 s 差 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ])
    labels = ('全部雲端覆寫', '方向相反的雲端覆寫', '方向相同的雲端覆寫', '永久保留的本機證據')
    for name, label in zip(INTERVENTIONS, labels):
        d = overrides[name]
        secs = ' | '.join(f'{effect(k, name):+.1f}' for k in ('wrong_s', 'same_color_s', 'false_lock_s', 'lost_s'))
        lines.append(f"| {label} | {d['removed_pairs']} | {effect('correct_ticks', name):+d} | "
                     f"{100 * effect('follow_rate', name):+.2f} | {secs} |")
    lines.extend([
        '', '## 重現與 SHA-256', '',
        '以指定的 Python 執行下列命令。資料來源與完整輸入雜湊列在'
        ' [MANIFEST.md](../../report/tracker/data/ablation-ae/MANIFEST.md)。', '',
        '```sh',
        'PYTHONPATH=src .venv/bin/python scripts/evaluation/tracker_ablation_ae.py \\',
        '  --pack local/evidence/e8-pack-20261128/pack \\',
        '  --mac-index local/evidence/e8-pack-20261128/mac_index.json \\',
        '  --gt-dir local/evidence/e3-gt-rebuilt-20261130 --gt-dir local/evidence/e6-formal-20261127 \\',
        '  --f4-report local/evidence/f4-658-20261122/report.json \\',
        '  --n5-run local/evidence/tracker-n5-cloud-20261201/r1 \\',
        '  --reid local/evidence/tracker-n6-20261130/scores.json \\',
        '  --out report/tracker/data/ablation-ae --doc docs/evaluation/TRACKER_ABLATION_AE_20261205.md',
        '```', '', '| 檔名（`report/tracker/data/ablation-ae/`） | SHA-256 |', '| --- | --- |',
    ])
    lines.extend(f'| `{name}` | `{sha}` |' for name, sha in hashes.items())
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pack', 'n5-run', 'reid', 'mac-index', 'f4-report', 'out'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--gt-dir', type=Path, action='append', required=True)
    parser.add_argument('--doc', type=Path)
    args = parser.parse_args(argv)
    entry = run(args)
    summary = compact(entry)
    args.out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, doc in (('entry_b.json', entry), ('summary.json', summary)):
        raw = (json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()
        (args.out / name).write_bytes(raw)
        hashes[name] = N.sha_bytes(raw)
    write_reports(args, entry, hashes)
    print(json.dumps({'gates': entry['gates'], 'sha256': hashes}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
