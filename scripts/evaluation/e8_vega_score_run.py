"""E8 Vega visual patrol: Mac scoring in one command (#811). SCORING SIDE (reads GT; never runs on Colab).

  python scripts/evaluation/e8_vega_score_run.py --run local/evidence/e8-vega-<date>/e8-vega-run-<date>-<label>.zip \
      --pack local/evidence/e8-vega-pack-20261129/pack --e8-pack local/evidence/e8-pack-20261128/pack \
      --mac-index local/evidence/e8-pack-20261128/mac_index.json --out local/evidence/e8-vega-<date>/score

Writes to --out: E8_VEGA_RESULTS.json and .md (per-case scores of VEGA_1HZ / B1_1HZ / VEGA_PERIOD / B1_5HZ, pooled scores,
per-point categories, the E3-C2 tick-78 diagnostic, latency breakdown, the expansion decision), e3c2_timeline_1hz.csv,
e3c2_timeline_period.csv, latency_breakdown.csv, points.csv. Exit 0 = scored; 2 = the run is incomplete (missing case results).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import e3_f4_score as F4  # noqa: E402
from amidst.evaluation import e8_vega as V  # noqa: E402
from amidst.evaluation import e8_vega_score as VS  # noqa: E402

SIZE = F4.SIZE


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def open_run(run: Path, tmp: Path) -> Path:
    """Run zip or folder -> the folder that holds RUN_NOTES.json. A zip is checked against its MANIFEST."""
    run = Path(run)
    if run.is_file():
        with zipfile.ZipFile(run) as zf:
            zf.extractall(tmp)
        roots = [p.parent for p in tmp.rglob('RUN_NOTES.json')]
        if len(roots) != 1:
            raise SystemExit(f'RUN_NOTES_NOT_UNIQUE {roots}')
        run = roots[0]
    man = run / 'MANIFEST.sha256'
    if man.is_file():
        for ln in man.read_text().splitlines():
            if ln.strip():
                digest, rel = ln.split('  ', 1)
                if sha256_file(run / rel) != digest:
                    raise SystemExit(f'RUN_MANIFEST_MISMATCH {rel}')
    return run


def load_kind(run: Path, kind: str, cid: str) -> dict | None:
    p = V.result_path(run, kind, cid)
    return json.loads(p.read_text())['result'] if p.is_file() else None


def metrics(S, a_ticks, rows, target, tick_us):
    return S.metrics(S.ticks_from_live(a_ticks, rows, target, tick_us=tick_us, size=SIZE), 'primary', tick_us)


def short(m: dict) -> dict:
    keys = ('follow_rate', 'wrong_camera_s', 'wrong_person_only_s', 'wrong_person_s', 'lost_s', 'false_lock_s', 'mislocalized_s',
            'visible_s', 'visible_ticks', 'counts')
    return {k: m.get(k) for k in keys}


def score(run_dir: Path, pack: Path, e8_pack: Path, mac_index: Path) -> dict:
    S = F4.load_scorer(ROOT / 'src' / 'amidst' / 'evaluation' / 'e3_scoring.py')
    notes = json.loads((run_dir / 'RUN_NOTES.json').read_text())
    cases = json.loads((pack / 'cases.json').read_text())
    gt_roots = json.loads(Path(mac_index).read_text())['gt_roots']
    per_case, points_all, missing = {}, {}, []
    pooled_in = {g: [] for g in VS.GROUPS}
    diag, timelines = None, {}
    for cid, case in cases.items():
        a_log = json.loads((Path(gt_roots[cid]) / 'gt-boxes' / f'{cid}.a-log.json').read_bytes())
        target, a_ticks = a_log['actor_id'], a_log['ticks']
        a_by = {t['tick']: t for t in a_ticks}
        b1 = json.loads((Path(e8_pack) / 'part2' / 'b1_frozen' / f'{cid}.json').read_text())['rows']
        q, pr = load_kind(run_dir, 'quality', cid), load_kind(run_dir, 'period', cid)
        if q is None:
            missing.append(f'quality/{cid}')
            continue
        a_1hz = VS.at_1hz(a_ticks)
        m = {'VEGA_1HZ': metrics(S, a_1hz, VS.at_1hz(q['rows']), target, VS.TICK_US_1HZ),
             'B1_1HZ': metrics(S, a_1hz, VS.at_1hz(b1), target, VS.TICK_US_1HZ),
             'B1_5HZ': metrics(S, a_ticks, b1, target, VS.TICK_US_5HZ)}
        if pr is not None:
            m['VEGA_PERIOD'] = metrics(S, a_ticks, pr['rows'], target, VS.TICK_US_5HZ)
        else:
            missing.append(f'period/{cid}')
        for g, v in m.items():
            pooled_in[g].append(v)
        pts = VS.point_rows(S, q['records'], a_by, target, SIZE)
        points_all[cid] = pts
        entry = {'scores': {g: short(v) for g, v in m.items()}, 'categories': VS.count_categories(pts),
                 'statuses': q['counts'], 'patrol_calls': len(q['records'])}
        if pr is not None:
            ages = [r['age_s'] for r in pr['records']]
            entry['period'] = {'period_s': pr['period_s'], 'calls': pr['calls'], 'statuses': pr['counts'],
                               'answer_age_p50_s': V.percentile(ages, .5), 'answer_age_p95_s': V.percentile(ages, .95),
                               'unapplied': len(pr.get('unapplied') or [])}
        abst = [p for p in pts if p['status'] == 'ABSTAIN']
        entry['abstain_open_loop'] = {'n': len(abst), 'choice_would_hit': sum(1 for p in abst if p['abstain_choice_hit'])}
        entry['order_probe'] = V.order_probe_summary(q['records'])      # position check (r2 probe; r1: first-option rate only)
        per_case[cid] = entry
        if q.get('diag'):
            d = q['diag']
            dp = VS.point_rows(S, [d], a_by, target, SIZE)[0]
            chosen = next((c for c in d['request']['candidates'] if c['id'] == d['choice']), None)
            diag = {**dp, 'chosen_camera': chosen and chosen['camera_id'], 'chosen_box': chosen and chosen['box'],
                    'history_from_tick': d.get('history_from_tick'), 'raw': d.get('raw')}
        if cid == 'E3-C2':
            timelines['1hz'] = VS.timeline(S, a_by, target, q['rows'], b1, pts, SIZE)
            if pr is not None:
                timelines['period'] = VS.timeline(S, a_by, target, pr['rows'], b1, [], SIZE, stride=1)
    pooled = {g: VS.pool(v) for g, v in pooled_in.items() if v}
    lat_recs_p = run_dir / 'latency' / 'records.json'
    latency = None
    if lat_recs_p.is_file():
        recs = json.loads(lat_recs_p.read_text())
        latency = V.latency_summary(recs)
        latency['calls'] = len(recs)
        latency['statuses'] = {s: sum(1 for r in recs if r['status'] == s) for s in V.STATUSES}
    else:
        missing.append('latency/records.json')
    decision = VS.expansion_decision(pooled['VEGA_1HZ'], pooled['B1_1HZ'], latency) if 'VEGA_1HZ' in pooled else None
    stop = VS.stop_rule([c['order_probe'] for c in per_case.values()]) if per_case else None
    cats = {c: sum(per_case[k]['categories'][c] for k in per_case) for c in VS.CATEGORIES}
    calls = {'quality_1hz': sum(e['patrol_calls'] for e in per_case.values()), 'diag': 1 if diag else 0,
             'latency_run': (latency or {}).get('calls', 0),
             'period_replay': sum((e.get('period') or {}).get('calls', 0) for e in per_case.values())}
    return {'schema_version': 'e8_vega_results_v1', 'generated_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            'identity': 'UNCONFIRMED', 'scorer_sha256': F4.SCORER_SHA, 'run_notes': {k: notes.get(k) for k in (
                'notebook_version', 'git_commit', 'smoke_mode', 'hardware', 'vega_provenance', 'rtdetr', 'pack_manifest_sha256',
                'deviations', 'run_label', 'candidate_period_s', 'detector_side_s', 'same_process')},
            'missing': missing, 'per_case': per_case, 'pooled': pooled, 'categories_total': cats, 'diag_e3c2_t78': diag,
            'latency': latency, 'expansion': decision, 'stop_rule': stop, 'calls': calls, 'timelines': timelines, 'points': points_all}


def render_md(r: dict) -> str:
    L = ['# E8 Vega 視覺輪巡結果', '', f"產生時間 {r['generated_utc']}；身分 `UNCONFIRMED`；評分器 `{r['scorer_sha256'][:8]}`。", '']
    rn = r['run_notes']
    L += [f"- notebook {rn.get('notebook_version')}，commit `{rn.get('git_commit')}`，SMOKE={rn.get('smoke_mode')}",
          f"- GPU：{(rn.get('hardware') or {}).get('gpu_name', 'UNKNOWN')}；Vega：{json.dumps(rn.get('vega_provenance'), ensure_ascii=False)}",
          f"- 呼叫數：{json.dumps(r['calls'])}", '']
    if r['missing']:
        L += [f"**缺少：** {', '.join(r['missing'])}", '']
    if rn.get('deviations'):
        L += ['## 偏離'] + [f'- {d}' for d in rn['deviations']] + ['']
    e = r.get('expansion')
    if e:
        L += ['## 擴跑判斷', '', VS.table_md(['項目', '結果'], [[k, v] for k, v in e['checks'].items()]), '',
              f"Vega 1 Hz：跟對率 {e['vega']['follow_rate']}、錯鏡 {e['vega']['wrong_camera_s']} s、失聯 {e['vega']['lost_s']} s；"
              f"同時點 Baseline：{e['b1']['follow_rate']}、{e['b1']['wrong_camera_s']} s、{e['b1']['lost_s']} s。"
              f"端到端暖機 p95 {e['end_to_end_p95_s']} s。**是否擴跑 28 段：{'是' if e['expand_to_28'] else '否'}**", '']
    sr = r.get('stop_rule')
    if sr:
        fmt = lambda v: 'n/a' if v is None else f'{v:.3f}'
        L += ['## 停止規則（定案文件偏離紀錄，預先宣告）', '',
              VS.table_md(['項目', '比例', '門檻', '觸發'], [[k, fmt(v), sr['thresholds'][k], k in sr['triggered']]
                                                     for k, v in sr['rates'].items()]), '',
              f"計數：{json.dumps(sr['counts'])}。**STOP_RULE：{sr['verdict']}**", '']
    rows = []
    for cid, c in r['per_case'].items():
        for g in VS.GROUPS:
            s = c['scores'].get(g)
            if s:
                rows.append([cid, F4.arm_label(g), s['follow_rate'], s['wrong_camera_s'], s['wrong_person_only_s'], s['lost_s'], s['false_lock_s'],
                             s['visible_s']])
    for g, s in r['pooled'].items():
        rows.append(['合計', F4.arm_label(g), s['follow_rate'], s['wrong_camera_s'], s['wrong_person_only_s'], s['lost_s'], s['false_lock_s'],
                     s['visible_s']])
    L += ['## 逐案分數', '', '1 Hz 組每個樣本代表 1 s；5 Hz 組每 tick 0.2 s。', '',
          VS.table_md(['段', '組', '跟對率', '錯鏡 s', '錯人 s', '失聯 s', '盲區誤鎖 s', '可見 s'], rows), '']
    L += ['## 逐點分類（Vega 1 Hz）', '', VS.table_md(['分類', '中文', '次數'], [[k, VS.CATEGORY_ZH[k], v]
                                                                       for k, v in r['categories_total'].items()]), '']
    st = [[cid, *[c['statuses'].get(s, 0) for s in V.STATUSES]] for cid, c in r['per_case'].items()]
    L += ['## 回覆狀態（1 Hz）', '', VS.table_md(['段', *V.STATUSES], st), '']
    op = [[cid, c['order_probe']['rounds_2plus'], c['order_probe']['chose_first_option'], c['order_probe']['probes'],
           c['order_probe']['probe_same_choice'], c['order_probe']['probe_chose_new_first_option']]
          for cid, c in r['per_case'].items() if c.get('order_probe')]
    if op:
        L += ['## 位置檢查（2 個以上候選的輪）', '', '倒序探針不套用；同一人＝倒序後仍選同一個 ID，新第一＝倒序後改選新的第一個選項。', '',
              VS.table_md(['段', '輪數', '選第一個選項', '倒序探針', '同一人', '新第一'], op), '']
    if r.get('diag_e3c2_t78'):
        d = r['diag_e3c2_t78']
        L += ['## E3-C2 第 78 tick 診斷', '', f"回覆 `{d['status']}` 選 `{d['choice']}`（{d.get('chosen_camera')}）；合格框 {d['qualifying_ids']}；"
              f"分類 {VS.CATEGORY_ZH[d['category']]}；歷史取自第 {d.get('history_from_tick')} tick。", '']
    lat = r.get('latency')
    if lat:
        seg = lat['segments']
        L += ['## 延遲分解（暖機）', '', VS.table_md(['段', 'p50 s', 'p95 s', 'mean s', 'max s'],
                                                [[k, v['p50'], v['p95'], v['mean'], v['max']] for k, v in seg.items()]), '',
              f"冷啟動首輪端到端 {(lat.get('cold_start_round') or {}).get('end_to_end_s')} s；1 Hz 逾期率 {lat.get('overrun_rate_1hz')}；"
              f"候選週期 {lat.get('candidate_period_s')} s（逾期率 {lat.get('overrun_rate_candidate_period')}）；"
              f"排程 1 Hz：{json.dumps(lat.get('at_1hz'))}；候選週期：{json.dumps(lat.get('at_candidate_period'))}", '']
    per = [[cid, c['period']['period_s'], c['period']['calls'], c['period']['statuses'].get('SKIPPED'), c['period']['statuses'].get('EXPIRED'),
            c['period']['answer_age_p50_s'], c['period']['answer_age_p95_s']] for cid, c in r['per_case'].items() if c.get('period')]
    if per:
        L += ['## 實測週期重播', '', VS.table_md(['段', '週期 s', '呼叫', '跳輪', '逾期', '答案年齡 p50 s', 'p95 s'], per), '']
    return '\n'.join(L) + '\n'


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: ('|'.join(v) if isinstance(v, list) else v) for k, v in r.items()})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', type=Path, required=True)
    ap.add_argument('--pack', type=Path, required=True, help='the Vega pack (cases.json)')
    ap.add_argument('--e8-pack', type=Path, required=True, help='the E8 pack with part2/b1_frozen')
    ap.add_argument('--mac-index', type=Path, required=True, help='E8 mac_index.json (gt_roots)')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        run_dir = open_run(a.run, Path(tmp))
        res = score(run_dir, a.pack, a.e8_pack, a.mac_index)
    res['inputs'] = {'run': str(a.run), 'run_sha256': sha256_file(a.run) if a.run.is_file() else 'DIRECTORY'}
    (a.out / 'E8_VEGA_RESULTS.json').write_text(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False) + '\n')
    (a.out / 'E8_VEGA_RESULTS.md').write_text(render_md(res))
    write_csv(a.out / 'e3c2_timeline_1hz.csv', res['timelines'].get('1hz') or [])
    write_csv(a.out / 'e3c2_timeline_period.csv', res['timelines'].get('period') or [])
    if res.get('latency'):
        write_csv(a.out / 'latency_breakdown.csv', [{'segment': k, **v} for k, v in res['latency']['segments'].items()])
    write_csv(a.out / 'points.csv', [{'case_id': cid, **p} for cid, ps in res['points'].items() for p in ps])
    print(render_md(res))
    return 2 if res['missing'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
