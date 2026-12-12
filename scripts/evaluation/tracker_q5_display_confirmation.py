"""Test causal display confirmation on fixed #951 and Baseline tracking rows."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.evaluation import tracker_n1 as n1
from scripts.evaluation import tracker_q5_events as q5
from scripts.evaluation import tracker_q5_seed_retry as source
from scripts.evaluation import tracker_stage0 as stage0

ARM_NAMES = ('B1', 'OpenAI-calibrated-tau0.2', 'OpenAI-calibrated-dt-tau0.2')
POLICIES = {'confirm-2': (2, None), 'confirm-3': (3, None), 'confirm-2-gap-2': (2, 2)}
FOLLOW_DIVISOR = 50  # C3 permits a 1/50 drop in the visible correct fraction.
EVIDENCE_FIELDS = ('camera_tick', 'switch', 'switch_tick', 'reacquire', 'reacquire_tick', 'extra_moves')


def shown_camera(row):
    tr = row['tracking']
    if tr['state'] == 'TRACKING' and not tr['lost_ticks'] and tr['est_xy'] is not None:
        return tr['active_cam']
    return None


def confirm_display(rows, minimum, gap_minimum):
    """Use the original display to decide whether to show the current frame."""
    output = []
    accepted = pending = None
    previous_tick = None
    streak = raw_gap = 0
    counts = {'suppressed_ticks': 0, 'confirmed_changes': 0, 'gap_bypasses': 0}
    for row in rows:
        tick = row['tick']
        if previous_tick is not None and tick != previous_tick + 1:
            pending, streak, raw_gap = None, 0, 0
        previous_tick = tick
        camera = shown_camera(row)
        if camera is None or camera == accepted:
            pending, streak = None, 0
        elif accepted is None:
            accepted = camera
        else:
            streak = streak + 1 if camera == pending else 1
            pending = camera
            bypass = gap_minimum is not None and raw_gap >= gap_minimum
            if streak == minimum or bypass:
                accepted, pending, streak = camera, None, 0
                counts['confirmed_changes'] += 1
                counts['gap_bypasses'] += int(bypass)
            else:
                # Do not carry the previous camera's box into a new frame.
                row = {**row, 'tracking': dict(state='LOST', active_cam=None, lost_ticks=1, est_xy=None, box=None)}
                counts['suppressed_ticks'] += 1
        raw_gap = raw_gap + 1 if camera is None else 0
        output.append(row)
    return output, counts


def whole_tracking(inp, scorer, rows, regimes):
    result = stage0.score_group(scorer, inp, rows, regimes)
    totals = result['totals']
    n = sum(map(len, result['classes'].values())) - totals['gt_unknown_ticks']
    wrong = round(totals['wrong_person_s'] / stage0.TICK_S)
    blind_false = round(totals['false_lock_s'] / stage0.TICK_S)
    return {
        'known_ticks': n, 'visible_ticks': totals['visible_ticks'],
        'correct_ticks': sum(cls == 'CORRECT' for case in result['classes'].values() for cls in case.values()),
        'wrong_person_or_camera_ticks': wrong,
        'wrong_camera_ticks': round(totals['wrong_camera_s'] / stage0.TICK_S),
        'blind_false_lock_ticks': blind_false, 'lost_ticks': round(totals['lost_s'] / stage0.TICK_S),
        'whole_wrong_lock_ticks': wrong + blind_false,
    }


def criteria(before, after, before_tracking, after_tracking):
    if (before_tracking['known_ticks'], before_tracking['visible_ticks']) != (
            after_tracking['known_ticks'], after_tracking['visible_ticks']):
        raise ValueError('CONFIRMATION_CHANGED_SCORING_DENOMINATOR')
    correct_drop = before_tracking['correct_ticks'] - after_tracking['correct_ticks']
    return {
        'fewer_extra_moves': after['extra_moves_in_switch_windows'] < before['extra_moves_in_switch_windows'],
        'kept_reacquisitions': after['reacquire_status'].get('HIT', 0) >= before['reacquire_status'].get('HIT', 0),
        'kept_matched_switches': after['switch_status'].get('HIT', 0) >= before['switch_status'].get('HIT', 0),
        'follow_drop_at_most_2pp': FOLLOW_DIVISOR * correct_drop <= before_tracking['visible_ticks'],
        'no_more_wrong_locks': after_tracking['whole_wrong_lock_ticks'] <= before_tracking['whole_wrong_lock_ticks'],
    }


def event_changes(events, arm, base):
    changed = {}
    for event in events:
        old, new = (event['arms'][name] for name in (base, arm))
        differences = {key: [old.get(key), new.get(key)]
                       for key in EVIDENCE_FIELDS if old.get(key) != new.get(key)}
        if differences:
            changed[event['id']] = differences
    return changed


def evaluate(evidence, replay_path):
    pack = n1.Pack(evidence / 'e8-pack-20261128' / 'pack')
    cases = json.loads(pack.read('part2/cases.json'))
    b1 = {c: json.loads(pack.read(m['b1_frozen']))['rows'] for c, m in cases.items()}
    openai = source.openai_rows(evidence, replay_path)
    arms = {'B1': b1, **{name: openai[name] for name in ARM_NAMES if name != 'B1'}}
    source.validate_clocks(arms, b1)
    policies, counts_by_arm = {}, {}
    for base in ARM_NAMES:
        for policy, (minimum, gap_minimum) in POLICIES.items():
            name = f'{base}/{policy}'
            policies[name] = base
            arms[name], counts_by_arm[name] = {}, {}
            for case, rows in sorted(arms[base].items()):
                arms[name][case], counts_by_arm[name][case] = confirm_display(rows, minimum, gap_minimum)

    # The display rows have been finalized without loading the evaluation labels.
    inp, scorer, anchors, _, gt_set, f4 = q5.load_evaluation(evidence)
    events, scores = q5.score_arms(inp, scorer, anchors, arms, return_camera=True)
    regimes = stage0.regimes(inp)
    tracking = {name: whole_tracking(inp, scorer, rows, regimes) for name, rows in arms.items()}
    outcomes = {}
    for name, base in policies.items():
        gates = criteria(scores[base], scores[name], tracking[base], tracking[name])
        per_case = counts_by_arm[name]
        display = {k: sum(d[k] for d in per_case.values()) for k in next(iter(per_case.values()))}
        if display['confirmed_changes'] != scores[name]['camera_changes_total']:
            raise ValueError(f'CONFIRMED_CHANGE_COUNT_MISMATCH {name}')
        outcomes[name] = {
            'baseline': base, 'gates': gates, 'meets_all': all(gates.values()),
            'display': display,
            'pairing': source.paired(events, name, base), 'event_changes': event_changes(events, name, base),
        }
    return {
        'schema': 'amidst.tracker-q5-display-confirmation.v1', 'exploratory': True, 'identity': 'UNCONFIRMED',
        'cases': len(inp['cases']), 'ticks_per_arm': sum(map(len, b1.values())), 'tick_us': stage0.TICK_US,
        'scope': {'anchors': len(events), 'switch_required': sum(e['switch_required'] for e in events),
                  'reappearances': sum(e['kind'] == 'reappear' for e in events)},
        'inputs': {'openai_score_sha256': source.OPENAI_SCORE_SHA, 'openai_replay_sha256': stage0.sha_file(replay_path),
                   'e8_manifest_sha256': n1.PACK_MANIFEST_SHA, 'gt_set': gt_set, 'f4_b1_cases_matched': f4,
                   'gt_list_sha256': inp['gt_list_sha256'], 'mac_index_sha256': stage0.MAC_INDEX_SHA,
                   'frozen_catalogs': q5.CATALOGS, 'scorer_sha256': stage0.F4.SCORER_SHA},
        'policies': {name: {'consecutive_ticks': params[0], 'raw_empty_gap_bypass_ticks': params[1]}
                     for name, params in POLICIES.items()},
        'event_summaries': scores, 'tracking': tracking, 'outcomes': outcomes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--openai-rows', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.evidence, args.openai_rows), sort_keys=True, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
