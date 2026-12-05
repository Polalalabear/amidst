"""CX-H6: adapt validated camera-local core sightings to the F3 main-screen protocol.

Only the demo server opts in. Parameter/status/source hashes are retained; no
approval is manufactured. The shared ServiceTrackDecider owns M1 and caching.
"""
from math import dist, isfinite

from amidst.q1q5.core_query import execute_core_track, validate_track_request, CoreRequestError, _blind_for_track, _GT_READ
from amidst.q1q5.cross_camera_demo import Observation, Track, Parameters, response
from amidst.q1q5.service_agent_q5 import colors_of
from amidst.q1q5.store import canonical_hash


def resolve_manual_seed(selection, tracks, as_of_us):
    if selection is None:
        return None
    if 'observation_id' in selection:
        oid = selection['observation_id']
        matches = [
            (track.track_ref, obs.timestamp_us)
            for track in tracks for obs in track.observations
            if obs.observation_id == oid and obs.timestamp_us < as_of_us
        ]
        if len(matches) != 1:
            raise CoreRequestError('MANUAL_SEED_UNKNOWN')
        ref, stamp = matches[0]
        return {'track_ref': ref, 'at_us': stamp, 'observation_id': oid}
    if selection['at_us'] > as_of_us or not any(t.track_ref == selection['track_ref'] for t in tracks):
        raise CoreRequestError('MANUAL_SEED_UNKNOWN')
    return selection


# Bounded 8CAM demo evidence. The 4 m tolerance uses the LIVE relock radius as an engineering reference.
MAX_CROSS_CAMERA_DISPLACEMENT_M = 4.0
# A small vertical change to an indoor box bottom can move a distant floor
# projection by metres. Use a calibrated sensitivity allowance per box.
INDOOR_FOOTPOINT_HEIGHT_FRACTION = 0.03
INDOOR_GAP_ALLOWANCE_M_S = 2.5
OUTDOOR_REGION = 'OUT_W'


def projected_handoff_gate(catalog, camera_graph, observations):
    from amidst.live_mode.tracker import Projector

    cameras = {c['camera_id']: c for c in catalog['cameras']}
    projector = Projector(list(cameras.values()))
    points = {}
    outdoor = {c['camera_id'] for c in camera_graph['cameras']
               if any(r['region_id'] == OUTDOOR_REGION for r in c['covered_regions'])}

    def point(observation, vertical_fraction=0.0):
        key = observation.observation_id, vertical_fraction
        if key not in points:
            camera = cameras.get(observation.camera_id)
            x1, _, x2, y2 = observations[observation.observation_id][1]['bbox_xyxy_px']
            xy = None
            if camera and y2 < camera['height'] - 4:
                width, height = camera['width'], camera['height']
                v = max(0, min(height - 1, y2 + height * vertical_fraction)) if vertical_fraction else y2
                xy = projector.ground(observation.camera_id, (x1 + x2) / 2, v, width, height)
            points[key] = xy if xy is not None and all(isfinite(value) for value in xy) else None
        return points[key]

    def projection_radius(observation, center):
        high = point(observation, -INDOOR_FOOTPOINT_HEIGHT_FRACTION)
        low = point(observation, INDOOR_FOOTPOINT_HEIGHT_FRACTION)
        if high is None or low is None:
            return None
        return max(dist(center, high), dist(center, low))

    def gate(previous, candidate, edge, same_camera=False):
        if same_camera:
            # Short same-camera gaps: an unknown projection keeps the previous rule.
            a, b = point(previous), point(candidate)
            return 'SAME_CAMERA_DISPLACEMENT_EXCEEDED' if a and b and dist(a, b) > MAX_CROSS_CAMERA_DISPLACEMENT_M else None
        from_outdoor = previous.camera_id in outdoor
        to_outdoor = candidate.camera_id in outdoor
        if from_outdoor and to_outdoor:
            return None
        if from_outdoor != to_outdoor and edge is None:
            return 'CROSS_CAMERA_EDGE_UNAVAILABLE'
        a, b = point(previous), point(candidate)
        if a is None or b is None:
            return 'CROSS_CAMERA_PROJECTION_UNKNOWN'
        limit = MAX_CROSS_CAMERA_DISPLACEMENT_M
        if not from_outdoor and not to_outdoor:
            from_radius = projection_radius(previous, a)
            to_radius = projection_radius(candidate, b)
            if from_radius is None or to_radius is None:
                return 'CROSS_CAMERA_PROJECTION_UNKNOWN'
            elapsed_s = (candidate.timestamp_us - previous.timestamp_us) / 1_000_000
            limit = max(limit, INDOOR_GAP_ALLOWANCE_M_S * elapsed_s) + from_radius + to_radius
        if dist(a, b) > limit:
            return 'CROSS_CAMERA_DISPLACEMENT_EXCEEDED'
        return None

    return gate


def core_track(payload, run, *, decider=None, unavailable_reason=None, demo_default=False, display_positions=None, handoff_calibration=None):
    base = execute_core_track(payload, run, allow_demo_default=demo_default,
                              physical_prediction_available=True, display_positions=display_positions)
    norm = validate_track_request(payload, region_ids=run.catalog['region_ids'], class_labels=run.catalog['class_labels'],
                                  class_aliases=run.catalog['class_aliases'], color_labels=run.catalog['color_labels'],
                                  clock_mapping=run.bindings.clock)
    if base['status'] not in ('UNKNOWN', 'UNSUPPORTED'):
        obs = {o['observation_id']: (r, o) for r in run.bindings.index.records for o in r['detections'] or []}
        grouped = {}
        for sight in base['sightings']:
            target = grouped.setdefault((sight['camera_id'], sight['track_ref']), {})
            for oid in sight['observation_ids']:
                r, o = obs[oid]
                target[oid] = Observation(r['camera_id'], r['timestamp_us'], oid, o['score'], frozenset(colors_of(o)), o['class_label'])
        tracks = [Track(cam, ref, tuple(sorted(items.values(), key=lambda o: o.timestamp_us))) for (cam, ref), items in grouped.items()]
        manual = resolve_manual_seed(norm.get('manual_seed'), tracks, base['as_of_us'])
        index = run.bindings.index.manifest
        interval = index['sampling']['per_camera'][0]['index_interval_us']
        values = {p['name']: p['value'] for p in run.bindings.parameter_set['parameters']}
        transitions = {(e['from_camera_id'], e['to_camera_id']): e['transition_id'] for e in run.bindings.graphs.camera['transitions']}
        doc, _, _ = response(tracks, transitions, as_of_us=base['as_of_us'],
                             parameters=Parameters(sample_interval_us=interval, min_score=values['link_min_score'],
                                                   local_track_min_score=values['link_min_score']),
                             clock_mapping_sha256=run.bindings.clock_sha256, decider=decider,
                             manual=(manual['track_ref'], manual['at_us']) if manual else None,
                             start_with_manual=bool(manual and 'observation_id' in manual),
                             cross_camera_gate=projected_handoff_gate(handoff_calibration[0], run.bindings.graphs.camera, obs) if handoff_calibration else None,
                             local_grace_us=values['link_max_gap_us'] if handoff_calibration else 0)
        # F3's single-view chain retains colour-compatible candidates. Manual
        # re-selection must also offer the remaining independent people; keep
        # them explicitly unassociated rather than merging their identity.
        emitted = {(s['track_ref'], oid) for s in doc['sightings'] for oid in s['observation_ids']}
        extra = []
        for sight in base['sightings']:
            for oid in sight['observation_ids']:
                if (sight['track_ref'], oid) in emitted:
                    continue
                row, _ = obs[oid]
                stamp = row['timestamp_us']
                if extra and extra[-1]['track_ref'] == sight['track_ref'] and extra[-1]['range_us'][1] == stamp:
                    extra[-1]['range_us'][1] = min(stamp + interval, base['as_of_us'])
                    extra[-1]['observation_ids'].append(oid)
                else:
                    extra.append({**sight, 'range_us': [stamp, min(stamp + interval, base['as_of_us'])],
                                  'observation_ids': [oid], 'selected_for_single_view': False,
                                  'link_kind': 'LOCAL_SEED', 'association_state': 'UNASSOCIATED_LOCAL_CANDIDATE'})
        doc['sightings'] = sorted(doc['sightings'] + extra, key=lambda s: (s['range_us'][0], s['camera_id'], s['track_ref']))
        doc['resolved_scope'], doc['resolved_time'] = base['resolved_scope'], base['resolved_time']
        if base['status'] == 'PARTIAL':
            doc['status'] = 'PARTIAL'
        doc['reasons'] = list(dict.fromkeys(base['reasons'] + [r for r in doc['reasons'] if r != 'GRAPH_NOT_APPROVED']))
        if manual:
            doc['manual_seed'] = dict(manual, applied=any(r.get('reason') == 'OPERATOR_SELECTION' for r in doc['association_audit']))
        if doc['single_view'] and doc['single_view'][-1]['kind'] in {'GAP', 'LOST'}:
            selected = [s for s in doc['sightings'] if s.get('selected_for_single_view')]
            doc['blind'] = _blind_for_track(run, selected, doc['as_of_us'], display_positions)
        base = doc
    base['provenance'] = {'producer': 'demo-core-agent-track', _GT_READ: False, 'formal_eligible': False,
                          'parameter_mode': run.bindings.parameter_set['approval']['status'],
                          'parameter_set_sha256': run.bindings.parameter_sha256,
                          'association_scope': 'UNCONFIRMED_CROSS_CAMERA_HYPOTHESES'}
    if handoff_calibration:
        base['provenance']['recorded_handoff'] = {
            'calibration_sha256': handoff_calibration[1],
            'local_track_bridge_us': next((row['value'] for row in run.bindings.parameter_set['parameters'] if row['name'] == 'link_max_gap_us'), None),
            'outdoor_region': OUTDOOR_REGION,
            'max_cross_camera_displacement_m': MAX_CROSS_CAMERA_DISPLACEMENT_M,
            'indoor_footpoint_height_fraction': INDOOR_FOOTPOINT_HEIGHT_FRACTION,
            'indoor_gap_allowance_m_s': INDOOR_GAP_ALLOWANCE_M_S,
        }
    if payload.get('switch_mode') == 'AGENT_SEQUENTIAL':
        rows = [r for r in base.get('association_audit', []) if r.get('reason') == 'AGENT_SERVICE_DECISION']
        base['agent'] = {'switch_mode': 'AGENT_SEQUENTIAL', 'available': decider is not None, 'unavailable_reason': unavailable_reason,
                         'decisions': len(rows), 'adopted': sum(bool(r.get('adopted_track_ref')) for r in rows),
                         'fallbacks': sum(bool(r.get('fallback_reason')) for r in rows), 'model_calls_total': decider.calls if decider else 0,
                         'agent_used': any(r.get('reason') == 'AGENT_ASSOCIATION_HYPOTHESIS' for r in base.get('association_audit', []))}
    base['output_sha256'] = canonical_hash(base, exclude=('output_sha256', 'stats'))
    return base
