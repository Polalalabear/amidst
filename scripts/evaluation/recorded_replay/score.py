"""Offline scorer for exact r004 four-actor demo RGB. No tracker imports or network."""

import argparse
from collections import Counter
from hashlib import sha256
import importlib.util
import io
import json
from math import ceil, floor
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

LABEL_SOURCE_HEAD = '9031c2ccc07c2b60bdf65eb290f8996fa146b074'
SCENARIO = 'docs/evaluation/R004_A4B4_SCENARIO_V2_3_4ACTOR_DRAFT.json'
GEOMETRY = 'docs/evaluation/R004_SCENE_GEOMETRY_2D_V1.json'
GAIT = 'scripts/r004_natural_walk.py'
CATALOG = 'provenance/camera_catalog.json'
REFERENCES = (0, 50, 100, 150, -1)
TICK = 200_000
TRACKING_ONLY_EXCLUSION = 'CAM_ENTRY'
TARGET = 'T'


def target_visibility(support, min_inside=0.50, min_pixels=15):
    if support['body_inside_fraction'] < min_inside:
        return 'NOT_VISIBLE_AT_THRESHOLD'
    if support['exclusive_red'] >= min_pixels:
        return 'VISIBLE'
    if support['exclusive_red'] + support['shared_red'] >= min_pixels:
        return 'UNKNOWN_OVERLAP'
    return 'NOT_VISIBLE_AT_THRESHOLD'


def digest(raw):
    return sha256(raw).hexdigest()


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def source_blob(repo, path):
    return subprocess.check_output(['git', '-C', str(repo), 'show', f'{LABEL_SOURCE_HEAD}:{path}'])


def load_inputs(repo, safe, label):
    scenario_raw = source_blob(repo, SCENARIO)
    geometry_raw = source_blob(repo, GEOMETRY)
    gait_raw = source_blob(repo, GAIT)
    catalog_raw = (safe / CATALOG).read_bytes()
    run_raw = (safe / f'runs/{label}.json').read_bytes()
    receipt = json.loads(source_blob(repo, 'docs/operations/R004_V2_4ACTOR_BUNDLE_MANIFEST.json'))
    members = {row['relative_path']: row['sha256'] for row in receipt['files']}
    prefix = 'data/r004-4actor-natural-walk-eightcam-20261114/bundle/safe/'
    assert digest(run_raw) == members[prefix + f'runs/{label}.json']
    assert digest(catalog_raw) == members[prefix + CATALOG]
    run = json.loads(run_raw)
    cameras = {r['camera_id']: r for r in json.loads(catalog_raw)['cameras']}
    assert set(run['camera_ids']) == set(cameras) and run['fps'] == 5
    assert tuple(run['image_size_px']) == (960, 540)
    assert run['duration_us'] == TICK * run['sample_count_per_camera']
    pins = {cam: [] for cam in cameras}
    for frame in run['frames']:
        cam = frame['camera_id']
        assert frame['frame_index'] == len(pins[cam])
        assert frame['source_time_us'] == TICK * frame['frame_index']
        assert frame['sha256'] == members[prefix + frame['relative_path']]
        pins[cam].append(frame)
    assert all(len(entries) == run['sample_count_per_camera'] for entries in pins.values())

    gait_spec = importlib.util.spec_from_loader('scoring_gait', loader=None)
    gait = importlib.util.module_from_spec(gait_spec)
    exec(compile(gait_raw, GAIT, 'exec'), gait.__dict__)
    scene = next(r for r in json.loads(scenario_raw)['runs'] if r['scenario'] == label)
    floors = json.loads(geometry_raw)['floors']
    plans = {}
    for actor in scene['actors']:
        points = []
        for point in actor['waypoints']:
            x, y = point['xy']
            heights = [f['top_z_m'] for f in floors if min(f['x_m']) <= x <= max(f['x_m'])
                       and min(f['y_m']) <= y <= max(f['y_m'])]
            points.append({**point, 'z_m': point.get('z_m', max(heights, default=0))})
        plans[actor['actor_id']] = gait.WalkPlan(points, profile='walk')
    assert scene['duration_us'] == run['duration_us']
    meta = {
        'git_head': LABEL_SOURCE_HEAD, 'scenario_sha256': digest(scenario_raw),
        'geometry_sha256': digest(geometry_raw), 'gait_sha256': digest(gait_raw),
        'run_sha256': digest(run_raw), 'catalog_sha256': digest(catalog_raw),
        'rgb_pins_sha256': digest(compact({cam: [frame['sha256'] for frame in entries]
                                              for cam, entries in pins.items()})),
        'run_id': run['run_id'], 'clock_id': run['clock_id'], 'duration_us': run['duration_us'],
        'detection_records_sha256': members[prefix + f'indexes/{label}/detection_index.records.jsonl'],
    }
    return run, cameras, pins, plans, meta


def project(camera, point):
    matrix = np.asarray(camera['camera_to_world'])
    x, y, z = (np.asarray(point) - matrix[:3, 3]) @ matrix[:3, :3]
    depth = -z
    if not camera['clip_start'] < depth < camera['clip_end']:
        return None
    return [camera['cx'] + camera['fx'] * x / depth,
            camera['cy'] - camera['fy'] * y / depth]


def prism(camera, root, radius, low, high):
    xy = [(0, 0), (radius, 0), (-radius, 0), (0, radius), (0, -radius)]
    pixels = [project(camera, (root[0] + dx, root[1] + dy, root[2] + h))
              for dx, dy in xy for h in (low, high)]
    if any(pixel is None for pixel in pixels):
        return None
    xs, ys = zip(*pixels)
    return [min(xs), min(ys), max(xs), max(ys)]


def red_mask(hsv):
    h, s, v = hsv.transpose(2, 0, 1)
    return ((h <= 10) | (h >= 245)) & (s >= 130) & (v >= 70)


def load_mask(safe, frame):
    raw = (safe / frame['relative_path']).read_bytes()
    assert digest(raw) == frame['sha256'], frame['relative_path']
    with Image.open(io.BytesIO(raw)) as image:
        assert image.size == (960, 540)
        return red_mask(np.asarray(image.convert('HSV')))


def region(box, width=960, height=540):
    if box is None:
        return None
    x0, y0, x1, y1 = box
    a, b, c, d = max(0, floor(x0)), max(0, floor(y0)), min(width, ceil(x1)), min(height, ceil(y1))
    return np.s_[b:d, a:c] if a < c and b < d else None


def area(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


def intersection(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


def frame_labels(repo, safe, label):
    run, cameras, pins, plans, meta = load_inputs(repo, safe, label)
    frame_rows = {}
    for cam, camera in sorted(cameras.items()):
        entries = pins[cam]
        # Ignore immutable red scene pixels only. An actor can remain stationary for at
        # most a subset of these widely separated references. All sampled bytes are pinned.
        static = np.logical_and.reduce([load_mask(safe, entries[i]) for i in REFERENCES])
        for i, entry in enumerate(entries):
            time = i / run['fps']
            body_boxes = {}
            torso_boxes = {}
            for actor, plan in plans.items():
                if not plan.times[0] <= time <= plan.times[-1]:
                    continue
                root = plan.at(time)[0]
                body_boxes[actor] = prism(camera, root, 0.32, 0, 1.76)
                if actor != 'C':
                    torso_boxes[actor] = prism(camera, root, 0.32, 0.89, 1.47)
            mask = load_mask(safe, entry) & ~static
            torso_regions = np.zeros(mask.shape, dtype=np.uint8)
            for torso in torso_boxes.values():
                bounds = region(torso)
                if bounds is not None:
                    torso_regions[bounds] += 1
            support = {}
            for actor, torso in torso_boxes.items():
                bounds = region(torso)
                body = body_boxes[actor]
                inside = 0.0 if not body or not area(body) else area(intersection(body, [0, 0, 960, 540])) / area(body)
                red = shared = 0
                extent = None
                if bounds is not None:
                    actor_pixels = mask[bounds]
                    assigned = actor_pixels & (torso_regions[bounds] == 1)
                    red = int(assigned.sum())
                    shared = int(actor_pixels.sum()) - red
                    yy, xx = np.where(assigned)
                    if red:
                        extent = [int(xx.min() + bounds[1].start), int(yy.min() + bounds[0].start),
                                  int(xx.max() + bounds[1].start + 1), int(yy.max() + bounds[0].start + 1)]
                support[actor] = {
                    'exclusive_red': red, 'shared_red': shared, 'red_extent': extent,
                    'body_inside_fraction': round(inside, 6),
                }
            frame_rows[cam, i] = {
                'camera': cam, 'tick_index': i, 'rgb_sha256': entry['sha256'],
                'visibility': target_visibility(support[TARGET]),
                'body_boxes': body_boxes, 'torso_boxes': torso_boxes, 'pixel_support': support,
            }
    return {'schema': 'r004-four-actor-scorer-labels.v1', 'meta': meta,
            'rows': list(frame_rows.values())}


def iou(a, b):
    overlap = area(intersection(a, b))
    return overlap / (area(a) + area(b) - overlap)


def contains(box, x, y):
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def center(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def actor_match(box, evidence):
    matches = []
    for actor, body in evidence['body_boxes'].items():
        if body is None:
            continue
        hit = contains(body, *center(box)) or iou(box, body) >= 0.3
        if not hit:
            continue
        if actor == 'C':
            continue  # blue actor cannot be assigned by this red-visibility probe
        support = evidence['pixel_support'][actor]
        extent = support['red_extent']
        if extent is None or support['exclusive_red'] < 15:
            continue
        covering = area(intersection(box, extent)) / area(extent)
        if covering >= 0.5 and contains(box, *center(extent)):
            matches.append(actor)
    return matches


def load_observations(raw, meta):
    if digest(raw) != meta['detection_records_sha256']:
        raise ValueError('Detection bytes do not match the self-contained demo receipt')
    observations = {}
    for line in raw.splitlines():
        row = json.loads(line)
        for obs in row['detections'] or ():
            oid = obs['observation_id']
            entry = (row['camera_id'], row['timestamp_us'], row['rgb_file_sha256'], obs['bbox_xyxy_px'])
            if oid in observations:
                raise ValueError(f'Duplicate observation {oid}')
            observations[oid] = entry
    return observations


def classify(trace_row, grid, cams, reviewed):
    i = trace_row['tick_index']
    cam = trace_row['active_camera_id']
    shown = trace_row['bbox_xyxy']
    visible = [c for c in cams if grid[c, i]['visibility'] == 'VISIBLE']
    maybe = [c for c in cams if grid[c, i]['visibility'] == 'UNKNOWN_OVERLAP']
    result = {
        'visible_cameras': visible, 'unknown_cameras': maybe,
        'actor_candidates': [], 'settled_state': trace_row['lock_state'], 'classification': 'UNKNOWN',
        'reviewed_actor': None,
    }
    if cam is not None:
        assert trace_row['frame_index'] == i and trace_row['frame_rgb_file_sha256'] == grid[cam, i]['rgb_sha256']
    if shown is None:
        if visible:
            result['classification'] = 'VISIBLE_NO_BOX'
        elif not maybe:
            result['classification'] = 'BLIND_NO_BOX'
        return result
    if trace_row['stale'] or trace_row['box_timestamp_us'] != i * TICK or trace_row['box_camera_id'] != cam:
        result['classification'] = 'STALE_PROVENANCE'
        return result
    evidence = grid[cam, i]
    matches = actor_match(shown, evidence)
    result['actor_candidates'] = matches
    checked = reviewed.get(compact([trace_row['frame_rgb_file_sha256'], trace_row['detection_id'], shown]))
    if checked:
        if checked['camera'] != cam or checked['tick_index'] != i:
            raise ValueError('Visual annotation does not bind to this source camera or tick')
        result['reviewed_actor'] = checked['actor']
        matches = [checked['actor']]
    if matches == [TARGET]:
        result['classification'] = 'CORRECT' if cam in visible else 'TARGET_BELOW_VISIBILITY_THRESHOLD'
    elif len(matches) == 1 and matches[0] != TARGET and (visible or not maybe):
        if cam in visible:
            result['classification'] = 'WRONG_PERSON_SAME_CAMERA'
        elif cam in maybe:
            result['classification'] = 'WRONG_PERSON_CAMERA_VISIBILITY_UNKNOWN'
        elif visible:
            result['classification'] = 'WRONG_CAMERA_DISTRACTOR'
        else:
            result['classification'] = 'BLIND_DISTRACTOR_LOCK'
    elif len(matches) <= 1 and cam not in visible and cam not in maybe and (visible or not maybe):
        result['classification'] = 'WRONG_CAMERA_ACTOR_UNKNOWN' if visible else 'BLIND_BOX_ACTOR_UNKNOWN'
    return result


def summarize(rows):
    kinds = Counter(row['classification'] for row in rows)
    visible = sum(bool(row['visible_cameras']) for row in rows)
    unknown_visibility = sum(not row['visible_cameras'] and bool(row['unknown_cameras']) for row in rows)
    blind = len(rows) - visible - unknown_visibility
    flagged = sum(k for c, k in kinds.items() if c.startswith(('WRONG_', 'BLIND_DISTRACTOR_', 'BLIND_BOX_')))
    identity_wrong = sum(k for c, k in kinds.items() if c in {
        'WRONG_PERSON_SAME_CAMERA', 'WRONG_PERSON_CAMERA_VISIBILITY_UNKNOWN',
        'WRONG_CAMERA_DISTRACTOR', 'BLIND_DISTRACTOR_LOCK',
    })
    blind_wrong = kinds['BLIND_DISTRACTOR_LOCK'] + kinds['BLIND_BOX_ACTOR_UNKNOWN']
    wrong = [r for r in rows if r['classification'].startswith(('WRONG_', 'BLIND_DISTRACTOR_', 'BLIND_BOX_'))]
    seconds = lambda ticks: round(ticks * TICK / 1e6, 3)
    proportion = lambda numerator, denominator: round(numerator / denominator * 100, 4) if denominator else None
    outcome = {
        'tick_count': len(rows), 'duration_s': seconds(len(rows)), 'visible_ticks': visible,
        'visible_s': seconds(visible), 'blind_ticks': blind, 'blind_s': seconds(blind),
        'visibility_unknown_ticks': unknown_visibility, 'visibility_unknown_s': seconds(unknown_visibility),
        'follow_ticks': kinds['CORRECT'], 'follow_rate_pct_of_visible': proportion(kinds['CORRECT'], visible),
        'wrong_ticks': flagged, 'wrong_s': seconds(flagged), 'wrong_pct_full': proportion(flagged, len(rows)),
        'identity_established_distractor_ticks': identity_wrong, 'identity_established_distractor_s': seconds(identity_wrong),
        'wrong_blind_ticks': blind_wrong, 'wrong_blind_s': seconds(blind_wrong),
        'wrong_pct_of_blind': proportion(blind_wrong, blind),
        'visible_no_box_ticks': kinds['VISIBLE_NO_BOX'], 'visible_no_box_s': seconds(kinds['VISIBLE_NO_BOX']),
        'settled_lost_ticks': sum(r['settled_state'] == 'LOST' for r in rows),
        'settled_lost_s': seconds(sum(r['settled_state'] == 'LOST' for r in rows)),
        'settled_lost_visible_ticks': sum(r['settled_state'] == 'LOST' and bool(r['visible_cameras']) for r in rows),
        'settled_lost_wrong_ticks': sum(r['settled_state'] == 'LOST' for r in wrong),
        'unclassified_ticks': kinds['UNKNOWN'] + kinds['STALE_PROVENANCE'],
        'boxes_reviewed_ticks': sum(r['reviewed_actor'] is not None for r in rows),
        'classes': dict(sorted(kinds.items())),
        'first_wrong': wrong[0] if wrong else None,
        'last_wrong_before_33s': next((r for r in reversed(wrong) if r['timestamp_us'] < 33_000_000), None),
    }
    return outcome


def score(labels, trace, reviewed, observations, require_review):
    meta = labels['meta']
    if trace['clock_id'] != meta['clock_id'] or trace['duration_us'] != meta['duration_us']:
        raise ValueError('Replay clock or duration does not match exact RGB source')
    ticks = meta['duration_us'] // TICK
    if trace['interval_us'] != TICK or len(trace['rows']) != ticks:
        raise ValueError('Replay does not contain every exact 5 Hz tick')
    grid = {(row['camera'], row['tick_index']): row for row in labels['rows']}
    all_cams = sorted(trace['camera_geometry'])
    expected_grid = {(cam, i) for cam in all_cams for i in range(ticks)}
    if len(all_cams) != 8 or len(grid) != len(labels['rows']) or set(grid) != expected_grid:
        raise ValueError('Scorer labels do not cover the exact eight-camera frame grid')
    rgb_pins = {cam: [grid[cam, i]['rgb_sha256'] for i in range(ticks)] for cam in all_cams}
    expected_rgb = meta['rgb_pins_sha256']
    if digest(compact(rgb_pins)) != expected_rgb or trace['rgb_frames_manifest_sha256'] != expected_rgb:
        raise ValueError('Frame grid does not match exact RGB source')
    outputs = {}
    for suffix, cams in [('all8', all_cams), ('tracking7', [cam for cam in all_cams if cam != TRACKING_ONLY_EXCLUSION])]:
        rows = []
        for i, raw in enumerate(trace['rows']):
            assert raw['tick_index'] == i and raw['timestamp_us'] == i * TICK
            if raw['bbox_xyxy'] is not None and not raw['stale']:
                expected = (raw['active_camera_id'], raw['timestamp_us'],
                            raw['frame_rgb_file_sha256'], raw['bbox_xyxy'])
                if observations.get(raw['detection_id']) != expected:
                    raise ValueError(f'Current display does not bind to an indexed box at tick {i}')
                review_key = compact([raw['frame_rgb_file_sha256'], raw['detection_id'], raw['bbox_xyxy']])
                if require_review and review_key not in reviewed:
                    raise ValueError(f'Current display lacks an exact-pixel visual annotation at tick {i}')
            rows.append({**raw, **classify(raw, grid, cams, reviewed)})
        outputs[suffix] = {'summary': summarize(rows), 'rows': rows}
    return outputs


def compact_summary(report, frame_truth):
    primary = {'minimum_projected_body_fraction': 0.5, 'minimum_exclusive_red_torso_pixels': 15}
    alternate = []
    for in_frame, red in [(0.25, 15), (0.50, 5), (0.50, 30), (0.50, 200), (0.75, 15)]:
        per_tick = {}
        for row in frame_truth['rows']:
            kind = target_visibility(row['pixel_support'][TARGET], in_frame, red)
            values = per_tick.setdefault(row['tick_index'], set())
            values.add(kind)
        visible = sum('VISIBLE' in s for s in per_tick.values())
        uncertain = sum('VISIBLE' not in s and 'UNKNOWN_OVERLAP' in s for s in per_tick.values())
        alternate.append({
            'minimum_projected_body_fraction': in_frame,
            'minimum_exclusive_red_torso_pixels': red,
            'visible_ticks': visible, 'unknown_ticks': uncertain,
            'not_visible_at_threshold_ticks': len(per_tick) - visible - uncertain,
        })
    return {
        'schema': 'r004-demo-visual-adjudication-summary.v1',
        'source': report['source'], 'labels_sha256': report['labels_sha256'],
        'visual_reviews_sha256': report.get('reviewed_boxes_sha256'),
        'tick_us': TICK, 'primary_visibility_rule': primary, 'visibility_sensitivity_all8': alternate,
        'arms': [
            {'name': arm['name'], 'source_commit': arm['source_commit'], 'trace_sha256': arm['trace_sha256'],
             'all8': arm['scopes']['all8']['summary'],
             'tracking7': 'identical_to_all8' if arm['scopes']['all8']['summary'] == arm['scopes']['tracking7']['summary']
             else arm['scopes']['tracking7']['summary']}
            for arm in report['arms']
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest='command', required=True)
    labels = command.add_parser('labels')
    labels.add_argument('repo', type=Path)
    labels.add_argument('safe', type=Path)
    labels.add_argument('label', choices=['A4-1', 'B4-1'])
    labels.add_argument('out', type=Path)
    score_parser = command.add_parser('score')
    score_parser.add_argument('labels', type=Path)
    score_parser.add_argument('traces', type=Path, nargs='+')
    score_parser.add_argument('--reviewed', type=Path)
    score_parser.add_argument('--records', type=Path, required=True)
    score_parser.add_argument('--summary', type=Path)
    score_parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'labels':
        value = frame_labels(args.repo, args.safe, args.label)
    else:
        labels_raw = args.labels.read_bytes()
        frame_truth = json.loads(labels_raw)
        observations = load_observations(args.records.read_bytes(), frame_truth['meta'])
        value = {'source': frame_truth['meta'], 'labels_sha256': digest(labels_raw), 'arms': []}
        reviewed = {}
        if args.reviewed is not None:
            reviewed_raw = args.reviewed.read_bytes()
            reviewed_doc = json.loads(reviewed_raw)
            if reviewed_doc['reviewed_source_rgb_manifest_sha256'] != frame_truth['meta']['rgb_pins_sha256']:
                raise ValueError('Visual annotation source does not match exact replay')
            reviewed = {compact(row['key']): row for row in reviewed_doc['box_reviews']}
            if len(reviewed) != len(reviewed_doc['box_reviews']):
                raise ValueError('Duplicate visual annotation for an observation box')
            value['reviewed_boxes_sha256'] = digest(reviewed_raw)
        for path in args.traces:
            raw = path.read_bytes()
            trace = json.loads(raw)
            value['arms'].append({
                'name': trace['case'], 'source_commit': trace['production_source_sha'], 'trace_sha256': digest(raw),
                'scopes': score(frame_truth, trace, reviewed, observations, args.reviewed is not None),
            })
        if args.summary is not None:
            args.summary.write_text(json.dumps(compact_summary(value, frame_truth), indent=2) + '\n')
    args.out.write_bytes(compact(value) + b'\n')


if __name__ == '__main__':
    main()
