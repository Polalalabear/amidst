"""Explore an online NEEDS_PICK retry and score the #951 replay on T5 events."""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path

from amidst.live_mode.candidates import SAME_PERSON_M, group_candidates
from amidst.live_mode.tracker import Projector, Tracker
from scripts.evaluation import tracker_n1 as n1
from scripts.evaluation import tracker_q5_events as q5
from scripts.evaluation import tracker_stage0 as stage0

TARGET_COLOR = 'red'
REQUIRED_TICKS = 3
RETRY_SOURCE = 'NEEDS_PICK_RETRY_3'
BASELINES = ('N1-tau0.5', 'N1-tau0.2')
OPENAI_SCOPE = 'openai-full-950'
OPENAI_SCRIPT_SHA = '9248e7290cf5f7d3e905c69627268f290135ed0ec50d3093b5f487e03e3eef6e'
OPENAI_SCORE_SHA = '1747c909e31f258c13b587f50b3afd82dc51eca0cb509244e7bb37af2426f0a6'
OPENAI_ANSWERS_SHA = 'f9b8a09893ba067fac0e00b5649a72c26c8ff5589ca6f97ac81890105f6c0648'
TAU_REPORT_SHA = '44a7155b53147f98105071a5484e44992369caac481387f37bac719d65a9a07a'
B1_GRAPH_REL = 'configs/q1q5/graphs/r004/camera_graph_v3.json'
B1_GRAPH_SHA = '9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e'


def load_json(path, digest, purpose):
    return json.loads(stage0.read_pinned(path, digest, purpose))


def source_groups(row, tracker):
    copied = {camera: [dict(detection) for detection in detections]
              for camera, detections in row['dets'].items()}
    tracker.project_detections(copied, stage0.SIZE)
    return [g for g in group_candidates(copied) if g['color'] == TARGET_COLOR]


def retry_seed(observations, baseline, tracker):
    """Run the waiting-state policy on the present snapshot and prior streak."""
    selection = {'entered_needs_pick': None, 'groups_at_entry': None, 'unique_group_ticks': 0, 'max_streak': 0}
    history = []
    for row, old in zip(observations, baseline, strict=True):
        tick = row['tick']
        if tick != old['tick']:
            raise ValueError('SEED_RETRY_CLOCK_MISMATCH')
        # The existing decision has priority at this tick (including an earlier user pick).
        acquire = n1.first_acquire([old])
        if acquire is not None:
            selection['original_acquire_tick'] = tick
            break
        if old['tracking']['state'] != 'NEEDS_PICK':
            history.clear()
            continue
        groups = source_groups(row, tracker)
        if selection['entered_needs_pick'] is None:
            if len(groups) <= 1:
                raise ValueError('NEEDS_PICK_ENTRY_GROUPS_MISMATCH')
            selection.update(entered_needs_pick=tick, groups_at_entry=len(groups))
        if len(groups) != 1:
            history.clear()
            continue
        selection['unique_group_ticks'] += 1
        current = dict(groups[0], tick=tick)
        if history and (tick != history[-1]['tick'] + 1
                        or math.dist(current['est_xy'], history[-1]['est_xy']) >= SAME_PERSON_M):
            history.clear()
        history.append(current)
        selection['max_streak'] = max(selection['max_streak'], len(history))
        if len(history) == REQUIRED_TICKS:
            selection['candidate_streak'] = history
            break
    return selection


def openai_rows(evidence, path):
    """Validate full canonical per-case digests before any event scoring."""
    source = evidence / OPENAI_SCOPE
    score = load_json(source / 'summary.json', OPENAI_SCORE_SHA, 'OPENAI_SCORE')
    stage0.read_pinned(source / 'answers.jsonl', OPENAI_ANSWERS_SHA, 'OPENAI_ANSWERS')
    replay = json.loads(path.read_bytes())
    if replay['traces'] != score['traces'] or replay['rows'].keys() != score['traces'].keys():
        raise ValueError('OPENAI_TRACE_MISMATCH')
    cases_checked = 0
    for arm, case_rows in replay['rows'].items():
        checksums = score['traces'][arm]['rows_sha256']
        if case_rows.keys() != checksums.keys():
            raise ValueError(f'OPENAI_CASE_SET_MISMATCH {arm}')
        for case, rows in case_rows.items():
            if n1.sha_bytes(n1.dump_bytes(rows)) != checksums[case]:
                raise ValueError(f'OPENAI_ROWS_MISMATCH {arm} {case}')
            cases_checked += 1
    if cases_checked != 168:
        raise ValueError('OPENAI_REPLAY_SCOPE_MISMATCH')
    return {'OpenAI-' + arm: rows for arm, rows in replay['rows'].items()}


def replay_openai(evidence, deps, graph_root, output):
    source_path = deps / 'openai_full_950.py'
    stage0.read_pinned(source_path, OPENAI_SCRIPT_SHA, 'OPENAI_SCRIPT')
    spec = importlib.util.spec_from_file_location('openai_full_950', source_path)
    upstream = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(upstream)
    upstream.ROOT = graph_root
    p, v = [upstream.pinned(deps, name) for name in upstream.PINS]
    v.N.B1_GRAPH = graph_root / B1_GRAPH_REL
    stage0.read_pinned(v.N.B1_GRAPH, B1_GRAPH_SHA, 'B1_GRAPH')
    source = evidence / OPENAI_SCOPE
    score = load_json(source / 'summary.json', OPENAI_SCORE_SHA, 'OPENAI_SCORE')
    stage0.read_pinned(source / 'answers.jsonl', OPENAI_ANSWERS_SHA, 'OPENAI_ANSWERS')
    rows, traces, _ = upstream.replay(p, v, evidence, source)
    if traces != score['traces']:
        raise ValueError('OPENAI_TRACE_MISMATCH')
    with output.open('xb') as file:
        file.write(n1.dump_bytes({'rows': rows, 'traces': traces}))


def replay_retry(evidence, graph_root):
    pack = n1.Pack(evidence / 'e8-pack-20261128' / 'pack')
    cases = json.loads(pack.read('part2/cases.json'))
    graph = load_json(graph_root / B1_GRAPH_REL, B1_GRAPH_SHA, 'B1_GRAPH')
    catalog = json.loads(pack.read('part2/cameras.catalog.json'))
    tracker = Tracker(Projector(catalog['cameras']), target_color=TARGET_COLOR)
    b1 = {c: json.loads(pack.read(m['b1_frozen']))['rows'] for c, m in cases.items()}
    report = load_json(q5.ROOT / q5.TAU_REPORT, TAU_REPORT_SHA, 'TAU_REPORT')
    arms_dir = evidence / 'tracker-n3-tau-20261201' / 'arms'
    original = {arm: q5.read_arm(arms_dir, arm, report['arms'][arm], b1) for arm in BASELINES}
    recovery = {arm: dict(rows) for arm, rows in original.items()}
    decisions = {}
    for case, meta in sorted(cases.items()):
        rows = [json.loads(line) for line in pack.read(meta['ticks']).splitlines()]
        result = retry_seed(rows, b1[case], tracker)
        decisions[case] = result
        if not result.get('candidate_streak'):
            continue
        chosen = result['candidate_streak'][-1]
        tick = chosen['tick']
        for arm, tau in zip(BASELINES, (0.5, 0.2), strict=True):
            params = dict(n1.PARAMS, tau_show=tau)
            replayed, _ = n1.replay_case(rows, meta['cameras'], graph, (tick, chosen['est_xy']), params)
            if [r for r in replayed if r['tick'] < tick] != [r for r in original[arm][case] if r['tick'] < tick]:
                raise ValueError(f'SEED_RETRY_CHANGED_PRIOR_ROWS {arm} {case}')
            acquired = [(r['tick'], e) for r in replayed for e in r['events'] if e['type'] == 'ACQUIRE']
            if len(acquired) != 1 or acquired[0][0] != tick:
                raise ValueError(f'SEED_RETRY_ACQUIRE_MISMATCH {arm} {case}')
            acquired[0][1]['detail']['by'] = RETRY_SOURCE
            recovery[arm][case] = replayed
    return {'B1': b1, **original, **{'retry-' + name: rows for name, rows in recovery.items()}}, decisions


def validate_clocks(arms, baseline):
    for arm, rows in arms.items():
        if rows.keys() != baseline.keys():
            raise ValueError(f'SCORE_CASE_SET_MISMATCH {arm}')
        for case, case_rows in rows.items():
            if [r['tick'] for r in case_rows] != [r['tick'] for r in baseline[case]]:
                raise ValueError(f'SCORE_CLOCK_MISMATCH {arm} {case}')


def score_candidate(selection, labels, scorer):
    candidate = selection['candidate_streak'][-1]
    state = dict(state='TRACKING', active_cam=candidate['cam'], est_xy=candidate['est_xy'],
                 lost_ticks=0, box=candidate['bbox'])
    fake_display = [{'tick': candidate['tick'], 'tracking': state}]
    scored = scorer.ticks_from_live(labels['ticks'], fake_display, labels['actor_id'],
                                    tick_us=stage0.TICK_US, size=stage0.SIZE)
    return scorer.classify(scored[0]) if scored else 'GT_UNKNOWN'


def paired(events, arm, base, *, require_complete=True):
    """Pair jointly scorable events. Fixed-batch comparisons require complete pairs."""
    def match(row, metric):
        if metric == 'destination':
            if row.get('camera_tick') is not None:
                return True
            return False if row['switch'] == 'MISSED' else None
        status = row[metric]
        if status == 'HIT':
            return True
        if status in {'MISSED', 'ALREADY_AT_DESTINATION', 'NOT_RECOVERED'}:
            return False
        return None

    out = {}
    undetermined = {}
    for metric in ('destination', 'switch', 'reacquire'):
        counts = {'new_only': 0, 'baseline_only': 0, 'both': 0, 'neither': 0, 'undetermined': 0}
        for event in events:
            applicable = event['kind'] == 'reappear' if metric == 'reacquire' else event['switch_required']
            if not applicable:
                continue
            if event['unknown']:
                counts['undetermined'] += 1
                continue
            new = match(event['arms'][arm], metric)
            old = match(event['arms'][base], metric)
            if new is None or old is None:
                counts['undetermined'] += 1
                continue
            key = {(True, True): 'both', (True, False): 'new_only',
                   (False, True): 'baseline_only', (False, False): 'neither'}[new, old]
            counts[key] += 1
        if require_complete:
            count = counts.pop('undetermined')
            if count:
                undetermined[metric] = count
        out[metric] = counts
    if undetermined:
        raise ValueError(f'FROZEN_T5_UNDETERMINED_PAIRS {arm} vs {base}: {undetermined}')
    return out


def reacquire_bottlenecks(events, arm):
    out = {'reacquired': 0, 'reached_destination_without_target': 0, 'no_destination_display': 0, 'unknown_or_censored': 0}
    for event in events:
        row = event['arms'][arm]
        verdict = row['reacquire']
        if verdict == 'NOT_APPLICABLE':
            continue
        if verdict == 'HIT':
            out['reacquired'] += 1
        elif verdict != 'NOT_RECOVERED':
            out['unknown_or_censored'] += 1
        elif row['reappear_camera_tick'] is not None:
            out['reached_destination_without_target'] += 1
        else:
            out['no_destination_display'] += 1
    return out


def evaluate(evidence, graph_root, replay_path):
    retry_arms, decisions = replay_retry(evidence, graph_root)
    arms = {**retry_arms, **openai_rows(evidence, replay_path)}
    # Evaluator labels are first opened after both replay sources are fixed.
    inp, scorer, anchors, _, gt_set, f4 = q5.load_evaluation(evidence)
    validate_clocks(arms, inp['b1'])
    events, summaries = q5.score_arms(inp, scorer, anchors, arms, return_camera=True)
    changed = {case for case, result in decisions.items() if result.get('candidate_streak')}
    for case in sorted(changed):
        decisions[case]['seed_class'] = score_candidate(decisions[case], inp['gt'][case], scorer)
    regimes = stage0.regimes(inp)
    scores = {arm: stage0.score_group(scorer, inp, rows, regimes) for arm, rows in retry_arms.items()}
    comparators = {arm: arm.removeprefix('retry-') if arm.startswith('retry-') else 'B1'
                   for arm in arms if arm.startswith(('retry-', 'OpenAI-'))}
    return {
        'schema': 'amidst.tracker-q5-seed-and-openai.v1',
        'identity': 'UNCONFIRMED', 'exploratory': True, 'paid_calls': 0,
        'tick_us': stage0.TICK_US, 'cases': len(inp['cases']),
        'ticks_per_arm': sum(map(len, inp['b1'].values())),
        'scope': {'anchors': len(events), 'switch_required': sum(e['switch_required'] for e in events),
                  'reappearances': sum(e['kind'] == 'reappear' for e in events)},
        'inputs': {'e8_manifest_sha256': n1.PACK_MANIFEST_SHA, 'gt_set': gt_set,
                   'gt_list_sha256': inp['gt_list_sha256'], 'f4_b1_cases_matched': f4,
                   'scorer_sha256': stage0.F4.SCORER_SHA, 'mac_index_sha256': stage0.MAC_INDEX_SHA,
                   'frozen_catalogs': q5.CATALOGS, 'tau_report_sha256': TAU_REPORT_SHA,
                   'openai_score_sha256': OPENAI_SCORE_SHA, 'openai_answers_sha256': OPENAI_ANSWERS_SHA,
                   'openai_replay_script_sha256': OPENAI_SCRIPT_SHA,
                   'openai_trace_digests_matched': 168, 'b1_graph_sha256': B1_GRAPH_SHA},
        'policy': {'source': RETRY_SOURCE, 'state': 'NEEDS_PICK', 'color': TARGET_COLOR,
                   'streak_ticks': REQUIRED_TICKS, 'group_or_continuity_lt_m': SAME_PERSON_M},
        'seed_decisions': decisions, 'retry_changed_cases': sorted(changed),
        'tracking': {arm: {'totals': score['totals'], 'changed_cases': {c: score['per_case'][c] for c in sorted(changed)}}
                     for arm, score in scores.items()},
        'event_summaries': summaries,
        'event_pairs': {arm: {'baseline': base, **paired(events, arm, base)} for arm, base in comparators.items()},
        'reacquire_bottlenecks': {arm: reacquire_bottlenecks(events, arm) for arm in arms},
        'events': events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['replay-openai', 'score'])
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--graph-root', type=Path, required=True, help='Read-only root containing the archived graph paths')
    parser.add_argument('--openai-rows', type=Path, required=True, help='LOCAL replay output for replay-openai, input for score')
    parser.add_argument('--deps', type=Path, help='Pinned #951 replay scripts, required for replay-openai')
    args = parser.parse_args()
    if args.action == 'replay-openai':
        if args.deps is None:
            parser.error('replay-openai requires --deps')
        replay_openai(args.evidence, args.deps, args.graph_root, args.openai_rows)
    else:
        print(json.dumps(evaluate(args.evidence, args.graph_root, args.openai_rows), sort_keys=True,
                         indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
