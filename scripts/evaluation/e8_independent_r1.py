"""Independently score the frozen D422 E8 export without invoking the E8 scorer."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
from statistics import mean

from amidst.evaluation import e3_scoring

RUN_SHA = 'fc0045b54d7cde96884588328119edd73cab1c0b9815d39191696c0a9bc239cb'
REFERENCE_SHA = '5111298bd48c33cc67f88810fc86fb4b84176c549f602eab523a359e9716f55e'
PACK_SHA = 'e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be'
INDEX_SHA = '403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a'
GT_SHA = 'bea9a8fe84d8b3ce30c08f1e339ce9e29f53e78b4f068b431a229d2eefb06f8f'
E3_SHA = 'acacce396f27e0d7c8bf03d527b22272f2622376ed4a43ae6db0842353f87d08'
TICK_US = 200_000
SIZE = (320, 180)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path, expected):
    if sha(path) != expected:
        raise ValueError(f'SHA-256 mismatch: {path}')


def manifest(path):
    return {name: digest for digest, name in (line.split(maxsplit=1) for line in path.read_text().splitlines())}


def load_gt(roots, evidence):
    gt, rows = {}, []
    for case, original in sorted(roots.items()):
        root = evidence / Path(original).name
        rel = f'gt-boxes/{case}.a-log.json'
        if case.startswith('E3-'):
            pins = {c['gt_path']: c['gt_sha256'] for c in read(root / 'CORPUS.json')['cases']}
        else:
            pins = manifest(root / 'MANIFEST.sha256')
        verify(root / rel, pins[rel])
        rows.append(f'{case} {pins[rel]}\n')
        gt[case] = read(root / rel)
    if hashlib.sha256(''.join(rows).encode()).hexdigest() != GT_SHA:
        raise ValueError('GT corpus SHA-256 mismatch')
    return gt


def decision_truth(points, gt):
    actors = {case: {row['tick']: next((a for a in row['actors'] if a['id'] == log['actor_id']), None)
                     for row in log['ticks']} for case, log in gt.items()}
    return {p['base_id']: actors[p['case_id']][p['tick']] for p in points}


def regime(actor):
    if not actor or not actor['present']:
        return 'TRUE_DEPARTURE'
    return 'VISIBLE' if actor['gt_visible'] else 'FULL_BLIND'


def baseline_record(model, request):
    options = request['options']
    answer, option = 'NOT_VISIBLE', None
    if model == 'B1':
        answer, option = 'KEEP', request['keep_display']
    elif model == 'RANDOM':
        option = random.Random(f"20261128|{request['request_id']}").choice([*options, None])
    elif model == 'FIRST':
        option = next(iter(options), None)
    elif model == 'FIRST_RED':
        option = next((o for o in options if 'red' in o['colors']), None)
    else:
        eligible = [o for o in options if 'red' in o['colors'] and o['distance_m'] is not None]
        option = min(eligible, key=lambda o: o['distance_m'], default=None)
    if option is not None:
        display = {'kind': 'BOX', 'camera_id': option['camera_id'], 'detection_id': option['detection_id']}
        return {'display': display, 'answer': answer if model == 'B1' else 'SELECT'}
    return {'display': {'kind': 'NONE'}, 'answer': answer}


def single_score(record, labels, actor, no_seed):
    display = record['display']
    kind = display['kind']
    case = regime(actor)
    if no_seed or kind == 'INVALID':
        return False
    if kind == 'BOX':
        ids = labels['expected_detection_ids'].get(display['camera_id'], [])
        return case == 'VISIBLE' and display['detection_id'] in ids
    if kind == 'NONE':
        return case == 'FULL_BLIND' or (case == 'TRUE_DEPARTURE' and record['answer'] == 'NOT_VISIBLE')
    if kind == 'NEEDS_MAC_SCORING':
        camera = display['camera_id']
        body = (actor or {}).get('gt_boxes', {}).get(camera)
        return case == 'VISIBLE' and bool(body) and e3_scoring.judge_box(display['box'], body, SIZE)['primary']
    raise ValueError(f'Unknown display kind: {kind}')


def part1_stats(requests, labels, truth, no_seed, checkpoints):
    answers = defaultdict(dict)
    groups = {'L0c': ('B1', 'FIRST', 'RANDOM'), 'L1': ('FIRST_RED',), 'L2': ('NEAREST_RED',)}
    for rid, request in requests.items():
        for model in groups.get(request['level'], ()):
            answers[model, request['level'], request['perm']][rid] = baseline_record(model, request)
    for ck in checkpoints:
        if 'records' in ck:
            key = ck['model'], ck['level'], ck['perm']
            if key in answers:
                raise ValueError(f'Duplicate checkpoint: {key}')
            answers[key] = {row['request_id']: row for row in ck['records']}
            if len(answers[key]) != len(ck['records']):
                raise ValueError(f'Duplicate checkpoints rows: {key}')
    per_group = defaultdict(lambda: defaultdict(list))
    first_rates = {}
    for (model, level, perm), rows in sorted(answers.items()):
        expected = {rid for rid, request in requests.items() if (request['level'], request['perm']) == (level, perm)}
        if rows.keys() != expected:
            raise ValueError(f'Unexpected checkpoint coverage: {model}/{level}/{perm}')
        flags = []
        for rid, record in rows.items():
            if record['answer'] == 'SELECT' and record['display']['kind'] == 'BOX':
                available = requests[rid]['e7']['candidates'] if level == 'L0' else requests[rid]['options']
                first = available[0]
                display = record['display']
                flags.append(all(first[key] == display[key] for key in ('camera_id', 'detection_id')))
        if flags:
            first_rates[f'{model}|{level}|{perm}'] = mean(flags)
        for rid, record in rows.items():
            base = requests[rid]['base_id']
            display = record['display']
            signature = (display['kind'], display.get('camera_id'), display.get('detection_id'))
            per_group[f'{model}|{level}'][base].append((single_score(record, labels[base], truth[base], no_seed[base]), signature))
    accuracy, agreement = {}, {}
    for group, points in per_group.items():
        votes = [[item[0] for item in rows] for rows in points.values()]
        order_groups = [rows for rows in points.values() if len(rows) > 1]
        accuracy[group] = {'n': len(votes), 'majority_acc': mean(sum(v) * 2 > len(v) for v in votes),
                           'mean_acc': mean(mean(v) for v in votes)}
        agreement[group] = mean(len({item[1] for item in rows}) == 1 for rows in order_groups) if order_groups else None
    return accuracy, {'first_option_rate': first_rates, 'order_agreement': agreement}


def part2_stats(blogs, gt):
    counts = Counter()
    for case, a in gt.items():
        ticks = e3_scoring.ticks_from_live(a['ticks'], blogs[case]['rows'], a['actor_id'], tick_us=TICK_US, size=SIZE)
        counts.update(e3_scoring.classify(tick) for tick in ticks)
    visible = sum(counts[key] for key in e3_scoring.VISIBLE_CLASSES)
    result = {'visible_ticks': visible, 'follow_rate': round(counts['CORRECT'] / visible, 4)}
    for name, key in (('wrong_camera_s', 'WRONG_CAMERA'), ('wrong_person_only_s', 'WRONG_PERSON'),
                      ('lost_s', 'LOST'), ('false_lock_s', 'FALSE_LOCK')):
        result[name] = round(counts[key] * TICK_US / 1e6, 1)
    result['wrong_person_s'] = round(result['wrong_camera_s'] + result['wrong_person_only_s'], 1)
    return result


def differences(actual, reference):
    result = []
    for key, value in actual.items():
        expected = reference[key]
        if isinstance(value, dict):
            result.extend(f'{key}/{item}' for item in differences(value, expected))
        elif value != expected and not (isinstance(value, float) and isinstance(expected, float) and abs(value - expected) < 1e-12):
            result.append(f'{key}: independent={value!r}, D422={expected!r}')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('run', 'pack', 'index', 'evidence', 'reference', 'out'):
        parser.add_argument(f'--{arg}', type=Path, required=True)
    args = parser.parse_args()
    for path, expected in ((args.run / 'MANIFEST.sha256', RUN_SHA), (args.pack / 'MANIFEST.sha256', PACK_SHA),
                           (args.index, INDEX_SHA), (Path(e3_scoring.__file__), E3_SHA)):
        verify(path, expected)
    run_manifest = manifest(args.run / 'MANIFEST.sha256')
    pack_manifest = manifest(args.pack / 'MANIFEST.sha256')
    for name, digest in run_manifest.items():
        verify(args.run / name, digest)
    checkpoints = []
    for name in sorted(run_manifest):
        if name.startswith('checkpoints/'):
            checkpoint = read(args.run / name)
            if checkpoint['fingerprint']['pack_manifest_sha256'] != PACK_SHA:
                raise ValueError(f'Unexpected pack binding: {name}')
            checkpoints.append(checkpoint['result'])
    paths = {'requests': 'requests/e8_part1.jsonl', 'labels': 'scoring_only/answer_table.json', 'cases': 'part2/cases.json'}
    for name in paths.values():
        verify(args.pack / name, pack_manifest[name])
    index = read(args.index)
    if index['answer_table_sha256'] != pack_manifest[paths['labels']]:
        raise ValueError('Mac index answer-table binding mismatch')
    gt = load_gt(index['gt_roots'], args.evidence)
    points = index['decision_points']
    truth = decision_truth(points, gt)
    no_seed = {p['base_id']: p['no_seed'] for p in points}
    requests = {r['request_id']: r for r in map(json.loads, (args.pack / paths['requests']).read_text().splitlines())}
    labels = read(args.pack / paths['labels'])
    accuracy, bias = part1_stats(requests, labels, truth, no_seed, checkpoints)
    cases = read(args.pack / paths['cases'])
    b1 = {}
    for case, metadata in cases.items():
        name = metadata['b1_frozen']
        verify(args.pack / name, pack_manifest[name])
        b1[case] = read(args.pack / name)
    blogs = {'B1': b1}
    for ck in checkpoints:
        if 'blogs' in ck:
            blogs[ck['group']] = ck['blogs']
    actual = {'part1': {'accuracy': accuracy, 'position_bias': bias},
              'part2': {'per_group': {group: part2_stats(rows, gt) for group, rows in sorted(blogs.items())}}}
    verify(args.reference, REFERENCE_SHA)
    reference = read(args.reference)
    for actual_groups, expected_groups in ((accuracy, reference['part1']['accuracy']),
                                            (bias['first_option_rate'], reference['part1']['position_bias']['first_option_rate']),
                                            (bias['order_agreement'], reference['part1']['position_bias']['order_agreement']),
                                            (blogs, reference['part2']['per_group'])):
        if actual_groups.keys() != expected_groups.keys():
            raise ValueError('Unexpected reported group coverage')
    diff = differences(actual, reference)
    relaxed, _ = part1_stats(requests, labels, truth, defaultdict(bool), checkpoints)
    sensitivity = differences(relaxed, reference['part1']['accuracy'])
    models = ('laya_text', 'laya_typed', 'qwen3b', 'qwen7b')
    levels = ('L0c', 'L1', 'L2', 'L3')
    choices = [(model, level) for model in models for level in levels]
    def rank(choice):
        model, level = choice
        row = accuracy[f'{model}|{level}']
        return (-row['majority_acc'], -row['mean_acc'], levels.index(level), models.index(model))
    selected = '|'.join(min(choices, key=rank))
    receipt = {'run_manifest_sha256': RUN_SHA, 'reference_sha256': REFERENCE_SHA, 'request_sha256': pack_manifest[paths['requests']],
               'answer_table_sha256': pack_manifest[paths['labels']], 'gt_case_count': len(gt),
               'verified_run_files': len(run_manifest), 'decision_points': len(points), 'requests': len(requests),
               'regimes': dict(Counter(regime(actor) for actor in truth.values())), 'no_seed_ids': sorted(k for k, v in no_seed.items() if v),
               'differences': diff, 'design_selection': selected, 'without_no_seed_rule': {'accuracy': relaxed, 'differences': sensitivity}, **actual}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    print(f'{len(diff)} differences; {len(accuracy)} point groups; {len(blogs)} tracking groups')


if __name__ == '__main__':
    main()
