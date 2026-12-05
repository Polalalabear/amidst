"""Score frozen E3/E6 camera handoffs and reappearances from recorded display rows."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from scripts.evaluation import tracker_stage0 as stage0

ROOT = Path(__file__).resolve().parents[2]
CATALOGS = {
    'e3_live_cases_v1': '930e85fec4362315d11cea86886f9d84ce6a5b0cee10dc3e7802c6db4b99c50d',
    'e3_reappearances_v1': '850a232d4aca832b87262ee32ea8497ae0e6be82c9ac8ea2d5dba6177236fe49',
    'e6_scenarios_frozen_v1': '5bab27666bddcf4c4e089f8e442d19d263540e3ff158ca17ad8565c6e601b338',
}
TAU_REPORT = 'report/tracker/data/tau-sweep/tau_report.json'
REID_REPORT = 'report/tracker/data/n3-l/arms_report.json'
TAU_ARMS = ('N1-tau0.5', 'N1-tau0.2', 'N3-tau0.5', 'N3-tau0.2')
REID_ARM = 'N3-L'
E3_RETURNS = frozenset({'REAPPEAR', 'BRANCH_RETURN', 'SCREEN_RETURN'})
E6_PLACEMENT = {'GT_DETECTOR_handoff': 'handoff', 'GT_DETECTOR_reappear': 'reappear'}
WINDOW_TICKS = 15


@dataclass(frozen=True)
class Anchor:
    base_id: str
    case_id: str
    kind: str
    tick: int
    event_type: str


@dataclass(frozen=True)
class Event:
    anchor: Anchor
    end: int
    origins: frozenset[str]
    destinations: frozenset[str]
    requires_switch: bool
    gap_ticks: int | None
    unknown: str | None

    @property
    def shortened(self) -> bool:
        return self.end < self.anchor.tick + WINDOW_TICKS


def frozen_anchors(index: list, e3_catalogs: list, e6_catalog: dict) -> dict:
    by_key = {(d['case_id'], d['tick'], d['type']): d['base_id'] for d in index}
    if len(by_key) != len(index) or len(set(by_key.values())) != len(index):
        raise ValueError('E8_INDEX_DUPLICATE_ANCHOR')
    candidates = [
        ((case['case_id'], d['tick'], d['type']), 'reappear')
        for catalog in e3_catalogs for case in catalog['cases']
        for d in case['decision_points'] if d['type'] in E3_RETURNS
    ]
    candidates += [
        ((case['case_id'], d['tick'], d['type']), E6_PLACEMENT[d['placement']])
        for case in e6_catalog['formal_cases'] for d in case['actual_decision_points']
        if d['placement'] in E6_PLACEMENT
    ]
    if len({key[:2] for key, _ in candidates}) != len(candidates):
        raise ValueError('T5_DUPLICATE_EVENT_TICK')
    by_case = defaultdict(list)
    for (case_id, tick, event_type), kind in sorted(candidates):
        key = (case_id, tick, event_type)
        if key not in by_key:
            raise ValueError(f'T5_NOT_IN_E8_INDEX {key}')
        by_case[case_id].append(Anchor(by_key[key], case_id, kind, tick, event_type))
    return dict(by_case)


def camera_sets(gt_log: dict) -> tuple[dict, set]:
    visible, present = {}, set()
    for row in gt_log['ticks']:
        k = row['tick']
        actor = next(a for a in row['actors'] if a['id'] == gt_log['actor_id'])
        if actor['present']:
            present.add(k)
        if isinstance(actor.get('gt_visible'), list):
            visible[k] = frozenset(actor['gt_visible'] if actor['present'] else ())
    return visible, present


def event_window(anchor: Anchor, end: int, visible: dict, present: set) -> Event:
    tick = anchor.tick
    destinations = visible.get(tick, frozenset())
    previous = tick - 1
    while previous in present and visible.get(previous) == frozenset():
        previous -= 1
    old = visible.get(previous, frozenset())
    gap = tick - previous - 1
    discarded = old - destinations
    reason = None
    if not destinations or not old:
        reason = 'ANCHOR_OR_PRIOR_VISIBILITY_UNAVAILABLE'
    elif anchor.kind == 'reappear' and gap == 0:
        reason = 'REAPPEAR_WITHOUT_BLIND_GAP'
    elif anchor.kind == 'handoff' and gap == 0:
        # E6 freezes a handoff for a camera continuously visible before exit.
        discarded = frozenset(
            c for c in discarded if all(c in visible.get(k, ()) for k in range(tick - 11, tick))
        )
        if not discarded:
            reason = 'NO_ESTABLISHED_SOURCE_CAMERA_EXIT'
    elif anchor.kind == 'handoff' and (gap > 7 or not old.isdisjoint(destinations)):
        reason = 'SHORT_GAP_HANDOFF_NOT_SUPPORTED'
    required = anchor.kind == 'handoff' or (bool(old and destinations) and old.isdisjoint(destinations))
    return Event(anchor, end, discarded, destinations, required, gap if old else None, reason)


def display_changes(shown: dict) -> dict:
    previous = None
    changes = {}
    for tick, camera in sorted(shown.items()):
        if camera is None:
            continue
        if previous is not None and previous != camera:
            changes[tick] = (previous, camera)
        previous = camera
    return changes


def score_window(event: Event, scored: dict, visible: dict, changes: dict, scorer, *, return_camera=False) -> dict:
    anchor = event.anchor.tick
    window = range(anchor, event.end + 1)
    actions = [(k, *changes[k]) for k in window if k in changes]
    item = {'switch': 'NOT_APPLICABLE', 'reacquire': 'NOT_APPLICABLE', 'moves': actions}
    if event.unknown:
        if event.requires_switch:
            item['switch'] = 'UNKNOWN'
        if event.anchor.kind == 'reappear':
            item['reacquire'] = 'UNKNOWN'
        return item

    def allowed(k, camera):
        return camera in event.destinations and camera in visible.get(k, ())

    def verdict(found, *, unknown=False, otherwise='MISSED'):
        if found:
            return 'HIT'
        if unknown or any(k not in visible or k not in scored for k in window):
            return 'UNKNOWN'
        return 'CENSORED' if event.shortened else otherwise

    hits = [k for k in window if k in scored and allowed(k, scored[k].shown_camera)]
    if event.requires_switch:
        first_camera_tick = next(iter(hits), None)
        matched = next((k for k, old, new in actions if old in event.origins and allowed(k, new)), None)
        at_anchor = (first_camera_tick == anchor and anchor not in changes
                     and any(t.shown_camera is not None for k, t in scored.items() if k < anchor))
        status = verdict(matched is not None)
        if matched is None and at_anchor:
            status = 'ALREADY_AT_DESTINATION'
        item.update(switch=status, camera_tick=first_camera_tick, switch_tick=matched,
                    extra_moves=len(actions) - int(matched is not None))

    if event.anchor.kind == 'reappear':
        classes = {k: scorer.classify(scored[k]) for k in hits}
        restored = next((k for k in hits if classes[k] == 'CORRECT'), None)
        with_box = next((k for k in hits if classes[k] == 'CORRECT' and scored[k].boxes), None)
        item.update(reacquire=verdict(restored is not None, unknown='GT_UNKNOWN' in classes.values(),
                                    otherwise='NOT_RECOVERED'),
                    reacquire_tick=restored, reacquire_box_tick=with_box)
        if return_camera:
            item['reappear_camera_tick'] = next(iter(hits), None)
    return item


def delay(items: list, field: str) -> dict:
    values = [(r[field] - tick) for tick, r in items if r.get(field) is not None]
    return {'n': len(values), 'median_s': round(median(values) * stage0.TICK_S, 3) if values else None}


def arm_summary(items: list, n_moves: int) -> dict:
    per_switch = [(tick, row) for tick, row in items if row['switch'] != 'NOT_APPLICABLE']
    per_return = [(tick, row) for tick, row in items if row['reacquire'] != 'NOT_APPLICABLE']
    return {
        'camera_hits': sum(row.get('camera_tick') is not None for _, row in per_switch),
        'camera_delay': delay(per_switch, 'camera_tick'),
        'switch_status': dict(Counter(row['switch'] for _, row in per_switch)),
        'switch_delay': delay(per_switch, 'switch_tick'),
        'extra_moves_in_switch_windows': sum(row.get('extra_moves', 0) for _, row in per_switch),
        'switch_windows_with_extra_moves': sum(row.get('extra_moves', 0) > 0 for _, row in per_switch),
        'reacquire_status': dict(Counter(row['reacquire'] for _, row in per_return)),
        'reacquire_delay': delay(per_return, 'reacquire_tick'),
        'reacquire_box_delay': delay(per_return, 'reacquire_box_tick'),
        'camera_changes_total': n_moves,
        'camera_changes_outside_event_windows': n_moves - sum(len(row['moves']) for _, row in items),
    }


def read_arm(path: Path, arm: str, pins: dict, baseline: dict) -> dict:
    if set(pins) != set(baseline):
        raise ValueError(f'ARM_CASE_SET_MISMATCH {arm}')
    by_case = {}
    for case, receipt in sorted(pins.items()):
        raw = stage0.read_pinned(path / arm / f'{case}.rows.json', receipt['sha256'], 'ROW_HASH')
        doc = json.loads(raw)
        rows = doc['rows']
        if doc['case_id'] != case or doc['arm'] != arm or doc['identity'] != 'UNCONFIRMED':
            raise ValueError(f'ARM_ROW_PROVENANCE {arm} {case}')
        if len(rows) != receipt['ticks'] or [r['tick'] for r in rows] != [r['tick'] for r in baseline[case]]:
            raise ValueError(f'ARM_CLOCK_GRID_MISMATCH {arm} {case}')
        by_case[case] = rows
    return by_case


def load_evaluation(evidence: Path) -> tuple:
    e8 = evidence / 'e8-pack-20261128'
    index = json.loads(stage0.read_pinned(e8 / 'mac_index.json', stage0.MAC_INDEX_SHA, 'E8_INDEX'))
    pack = stage0.PinnedPack(e8 / 'pack', stage0.PACK_MANIFEST_SHA)
    scorer = stage0.load_scorer()
    inp = stage0.load_inputs(pack, index, [evidence / 'e3-gt-rebuilt-20261130', evidence / 'e6-formal-20261127'])
    gt_set = stage0.check_gt_set(inp)
    stage0.check_tick_coverage(inp)
    b1 = stage0.score_group(scorer, inp, inp['b1'], stage0.regimes(inp))
    if any(b1['totals'][key] != value for key, value in stage0.E8_B1.items()):
        raise ValueError('FROZEN_B1_TOTALS_MISMATCH')
    f4_matches = None
    if gt_set == 'rebuilt':
        f4 = evidence / 'f4-658-20261122' / 'report.json'
        raw = stage0.read_pinned(f4, stage0.F4_REPORT_SHA, 'F4_REPORT')
        f4_matches, diff = stage0.f4_case_differences(b1['per_case'], json.loads(raw))
        if f4_matches != 16 or diff:
            raise ValueError('REBUILT_F4_B1_CASE_MISMATCH')

    catalogs = [json.loads(stage0.read_pinned(ROOT / 'configs/evaluation' / f'{name}.json', sha, 'CATALOG_PIN'))
                for name, sha in CATALOGS.items()]
    anchors = frozen_anchors(index['decision_points'], catalogs[:2], catalogs[2])
    if sum(map(len, anchors.values())) != 64:
        raise ValueError('FROZEN_T5_ANCHOR_COUNT_MISMATCH')
    return inp, scorer, anchors, index, gt_set, f4_matches


def score_arms(inp: dict, scorer, anchors: dict, arms: dict, *, return_camera=False) -> tuple[list, dict]:
    events, arm_items, n_moves = [], defaultdict(list), Counter()
    for case, gt in sorted(inp['gt'].items()):
        visible, present = camera_sets(gt)
        case_anchors = anchors.get(case, [])
        last_tick = inp['b1'][case][-1]['tick']
        case_events = []
        for i, anchor in enumerate(case_anchors):
            next_anchor = case_anchors[i + 1].tick if i + 1 < len(case_anchors) else last_tick + 1
            end = min(anchor.tick + WINDOW_TICKS, last_tick, next_anchor - 1)
            case_events.append(event_window(anchor, end, visible, present))
        entries = [{'id': e.anchor.base_id, 'case': case, 'run': gt['run_id'], 'family': inp['cases'][case]['family'],
                    'type': e.anchor.event_type, 'kind': e.anchor.kind, 'tick': e.anchor.tick, 'end': e.end,
                    'gap_ticks': e.gap_ticks, 'shortened': e.shortened, 'switch_required': e.requires_switch,
                    'origins': sorted(e.origins), 'destinations': sorted(e.destinations), 'unknown': e.unknown,
                    'arms': {}} for e in case_events]
        for arm, by_case in arms.items():
            ticks = scorer.ticks_from_live(gt['ticks'], by_case[case], gt['actor_id'],
                                          tick_us=stage0.TICK_US, size=stage0.SIZE)
            scored = {t.t_us // stage0.TICK_US: t for t in ticks}
            moves = display_changes({k: t.shown_camera for k, t in scored.items()})
            n_moves[arm] += len(moves)
            for event, entry in zip(case_events, entries, strict=True):
                score = score_window(event, scored, visible, moves, scorer, return_camera=return_camera)
                entry['arms'][arm] = score
                arm_items[arm].append((event.anchor.tick, score))
        events.extend(entries)
    return events, {arm: arm_summary(arm_items[arm], n_moves[arm]) for arm in arms}


def evaluate(evidence: Path) -> dict:
    inp, scorer, anchors, index, gt_set, f4_matches = load_evaluation(evidence)
    tau, reid = (json.loads((ROOT / path).read_bytes()) for path in (TAU_REPORT, REID_REPORT))
    cache = evidence / 'tracker-n5-cloud-20261201' / 'r1'
    if not tau['passed'] or tau['gt_read'] or reid['gt_read'] or tau['source_sha256'] != reid['source_sha256']:
        raise ValueError('UPSTREAM_ARMS_PROVENANCE_MISMATCH')
    for name, checksum in tau['source_sha256'].items():
        stage0.read_pinned(cache / name, checksum, 'N5_CACHE_HASH')
    reid_pins = reid['arms'][REID_ARM]
    if not reid_pins['deterministic'] or any(reid_pins[k] for k in ('A2_A7_format_failures', 'A10_causal_failures', 'A14_failures')):
        raise ValueError('N3_L_GATES_FAILED')
    tau_path = evidence / 'tracker-n3-tau-20261201' / 'arms'
    reid_path = evidence / 'tracker-n3-reid-20261201' / 'arms'
    arms = {'B1': inp['b1']}
    arms.update({arm: read_arm(tau_path, arm, tau['arms'][arm], inp['b1']) for arm in TAU_ARMS})
    arms[REID_ARM] = read_arm(reid_path, REID_ARM, reid_pins['cases'], inp['b1'])
    events, arm_metrics = score_arms(inp, scorer, anchors, arms)
    return {
        'schema': 'amidst.tracker-q5-event-audit.v1', 'exploratory': True, 'identity': 'UNCONFIRMED',
        'tick_us': stage0.TICK_US, 'window_ticks_after_anchor_inclusive': WINDOW_TICKS,
        'cases': len(inp['cases']), 'cases_with_events': len(anchors), 'ticks_per_arm': sum(map(len, inp['b1'].values())),
        'anchors': len(events), 'other_frozen_e8_points': len(index['decision_points']) - len(events),
        'switch_opportunities': sum(e['switch_required'] and not e['unknown'] for e in events),
        'reappearances': sum(e['kind'] == 'reappear' and not e['unknown'] for e in events),
        'shortened_windows': sum(e['shortened'] for e in events),
        'unknown_events': sum(e['unknown'] is not None for e in events),
        'inputs': {'e8_manifest_sha256': stage0.PACK_MANIFEST_SHA, 'mac_index_sha256': stage0.MAC_INDEX_SHA,
                   'gt_set': gt_set, 'gt_list_sha256': inp['gt_list_sha256'], 'f4_b1_cases_matched': f4_matches,
                   'scorer_sha256': stage0.F4.SCORER_SHA, 'frozen_catalogs': CATALOGS,
                   'tau_report_sha256': stage0.sha_file(ROOT / TAU_REPORT),
                   'n3_l_report_sha256': stage0.sha_file(ROOT / REID_REPORT), 'n5_cache_sha256': tau['source_sha256']},
        'arms': arm_metrics, 'events': events,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True, help='Read-only LOCAL evidence root')
    args = parser.parse_args()
    print(json.dumps(evaluate(args.evidence), sort_keys=True, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
