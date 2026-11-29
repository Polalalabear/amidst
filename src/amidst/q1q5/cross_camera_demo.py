"""Non-formal association hypotheses from local tracks and static transitions.

This module accepts closed value objects only and performs no file or network I/O.
Camera connectivity permits a hypothesis; it never establishes identity or motion.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Observation:
    camera_id: str
    timestamp_us: int
    observation_id: str
    score: float
    colors: frozenset[str]
    class_label: str = "person"
    evidence_kind: str = "PERSON_DETECTION"


@dataclass(frozen=True)
class Track:
    camera_id: str
    track_ref: str
    observations: tuple[Observation, ...]


@dataclass(frozen=True)
class Parameters:
    sample_interval_us: int = 200_000
    handoff_max_gap_us: int = 6_000_000
    min_score: float = 0.4  # link threshold; enforced upstream by the runner's detection filter
    local_track_min_score: float = 0.3  # D148 seed/continuation floor for every local-track observation
    color_rule: str = 'NOT_NONE'
    parameter_mode: str = 'DEMO_DEFAULT'

    def __post_init__(self):
        if (type(self.sample_interval_us) is not int or self.sample_interval_us <= 0
                or type(self.handoff_max_gap_us) is not int or self.handoff_max_gap_us < 0
                or type(self.min_score) not in (int, float) or not 0 <= self.min_score <= 1
                or type(self.local_track_min_score) not in (int, float) or not 0 <= self.local_track_min_score <= 1
                or self.color_rule != 'NOT_NONE' or self.parameter_mode != 'DEMO_DEFAULT'):
            raise ValueError('DEMO_PARAMETERS_INVALID')


def single_view_sequence(sightings, *, as_of_us, bridge_gap_us=600_000):
    """D147 display sequence: bridge only same-camera gaps up to 0.6 s."""
    by_camera = {}
    for item in sightings:
        start, end = item['range_us']
        end = min(end, as_of_us)
        if start < end:
            by_camera.setdefault(item['camera_id'], []).append([start, end])
    valid = []
    for camera, intervals in by_camera.items():
        merged = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1] + bridge_gap_us:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        valid.extend({'camera_id': camera, 'range_us': pair} for pair in merged)
    if not valid:
        return []
    first_key = lambda item: (item['range_us'][0], -item['range_us'][1], item['camera_id'])
    chosen = min(valid, key=first_key)
    result = []
    def append(kind, camera, start, end):
        if (result and kind == 'ON_CAMERA' and result[-1]['kind'] == kind
                and result[-1]['camera_id'] == camera and result[-1]['range_us'][1] == start):
            result[-1]['range_us'][1] = end
        else:
            result.append({'kind': kind, 'camera_id': camera, 'range_us': [start, end],
                           'evidence_state': 'OBSERVED' if kind == 'ON_CAMERA' else 'UNKNOWN'})
    append('ON_CAMERA', chosen['camera_id'], *chosen['range_us'])
    time = chosen['range_us'][1]
    while time < as_of_us:
        active = [item for item in valid if item['range_us'][0] <= time < item['range_us'][1]]
        if active:
            chosen = min(active, key=lambda item: (-item['range_us'][1], item['camera_id']))
            append('ON_CAMERA', chosen['camera_id'], time, chosen['range_us'][1])
        else:
            future = [item for item in valid if item['range_us'][0] > time]
            if not future:
                append('LOST', None, time, as_of_us)
                break
            chosen = min(future, key=first_key)
            append('GAP', None, time, chosen['range_us'][0])
            append('ON_CAMERA', chosen['camera_id'], *chosen['range_us'])
        time = chosen['range_us'][1]
    return result


def _continuation_runs(observations):
    """(first, last) index pairs of consecutive BOX_CONTINUATION observations."""
    runs, first = [], None
    for i, obs in enumerate(observations):
        if obs.evidence_kind == 'BOX_CONTINUATION':
            first = i if first is None else first
        elif first is not None:
            runs.append((first, i - 1))
            first = None
    if first is not None:
        runs.append((first, len(observations) - 1))
    return runs


def associate(tracks, transitions, *, as_of_us, parameters, decider=None, manual=None, start_with_manual=False,
              cross_camera_gate=None, local_grace_us=0):
    """DEMO_DEFAULT associations, rescanning every indexed time after loss.

    Keep ambiguities in the audit and continue. A graph edge plus a <=6 s gap
    labels a handoff; later or edge-free matches are unconfirmed reacquisitions.
    Colour comes from evaluated person observations up to the decision time.
    The recorded-only local grace may bridge a short break in an already-linked
    camera track when its next observation is in the requested replay window.
    The same gate then also checks a same-camera reacquisition inside that grace.

    ``decider`` is an optional injected object (WP2, see agent_wiring.py) with
    ``handoff(ctx)`` and ``continuation(ctx)``; each returns ``(choice, audit_row)``.
    ``choice=None`` means "use the rule". With ``decider=None`` (the default) nothing
    below changes: output is byte-identical to the rule-only algorithm.

    ``manual=(track_ref, at_us)`` (F3, #657): the operator re-selected the target. At the first sample of that local
    track at or after ``at_us`` it becomes the current track (link_kind MANUAL_TARGET_SELECTION, reason
    OPERATOR_SELECTION); the automatic rule / Agent continue from there. An initial observation
    selection skips earlier automatic associations. Identity stays UNCONFIRMED.
    """
    if type(as_of_us) is not int or as_of_us < 0:
        raise ValueError('AS_OF_INVALID')
    available = []
    for track in tracks:
        observations = tuple(o for o in track.observations if o.timestamp_us < as_of_us)
        if observations:
            if (any(o.camera_id != track.camera_id or o.score < parameters.local_track_min_score for o in observations)
                    or any(a.timestamp_us >= b.timestamp_us for a, b in zip(observations, observations[1:]))):
                raise ValueError('LOCAL_TRACK_INVALID')
            available.append(Track(track.camera_id, track.track_ref, observations))
    if len({t.track_ref for t in available}) != len(available):
        raise ValueError('LOCAL_TRACK_INVALID')
    available.sort(key=lambda t: (t.observations[0].timestamp_us, t.camera_id, t.track_ref))
    samples = {t.track_ref: {o.timestamp_us: o for o in t.observations} for t in available}
    times = sorted({o.timestamp_us for t in available for o in t.observations})
    chain, events, audit = [], [], []
    current = None
    # F3 (#657): a decider with ``agent_mode`` (service_agent_track.ServiceTrackDecider) decides every loss itself: it is asked with
    # zero, one or many candidates (C3), sees candidates of a still-observed/overlapping camera (C4) and colour-incompatible ones
    # (C2), and while it waits the rule does not cut on its own. ``handoff`` returning None hands the decision to the rule (fallback).
    agent_mode = bool(getattr(decider, 'agent_mode', False))

    def known_colors(track, stamp):
        return next((o.colors for o in reversed(track.observations)
                     if o.timestamp_us <= stamp and o.colors and o.evidence_kind != 'BOX_CONTINUATION'), frozenset())

    manual_track = next((t for t in available if manual and t.track_ref == manual[0]), None)
    manual_done = manual_track is None
    anchor_at = 0
    for timestamp in times:
        if start_with_manual and not manual_done and timestamp < manual[1]:
            continue
        if not manual_done and timestamp >= manual[1] and timestamp in samples[manual_track.track_ref]:
            manual_done = True
            if current is None or current.track_ref != manual_track.track_ref:
                row = {'from_camera_id': current.camera_id if current else None, 'to_camera_id': manual_track.camera_id,
                       'timestamp_us': timestamp, 'transition_id': None, 'gap_us': None, 'link_kind': 'MANUAL_TARGET_SELECTION',
                       'from_track_ref': current.track_ref if current else None, 'to_track_ref': manual_track.track_ref,
                       'reason': 'OPERATOR_SELECTION', 'decided_by': 'USER', 'evidence_state': 'INFERRED', 'confidence': 'LOW',
                       'identity_verdict': 'UNCONFIRMED'}
                audit.append(row)
                if current is not None:
                    events.append(dict(row, first_grid_as_of_us=timestamp + parameters.sample_interval_us))
                current = manual_track
                chain.append((current, timestamp))
                anchor_at = len(chain) - 1      # the re-selected person is the target from here (reference crop, colour of candidates)
                continue
        if current is not None and timestamp in samples[current.track_ref]:
            for candidate in available:
                if candidate.track_ref != current.track_ref and candidate.observations[0].timestamp_us == timestamp:
                    audit.append({'reason': 'CURRENT_CAMERA_STILL_OBSERVED', 'timestamp_us': timestamp,
                                  'from_track_ref': current.track_ref, 'to_track_ref': candidate.track_ref,
                                  'identity_verdict': 'UNCONFIRMED'})
            continue
        last = next((obs for obs in reversed(current.observations) if obs.timestamp_us < timestamp), None) if current else None
        local_return = bool(last and local_grace_us and any(
            timestamp < obs.timestamp_us <= last.timestamp_us + local_grace_us for obs in current.observations
        ))
        eligible = []
        considered = []
        for candidate in available:
            if timestamp not in samples[candidate.track_ref]:
                continue
            if current is None:
                # A local continuation cannot become an initial person seed.
                if samples[candidate.track_ref][timestamp].colors and samples[candidate.track_ref][timestamp].class_label == 'person':
                    eligible.append((candidate, None))
                continue
            if candidate.track_ref == current.track_ref:
                continue
            gap = timestamp - (last.timestamp_us + parameters.sample_interval_us)
            same_camera = current.camera_id == candidate.camera_id
            edge = transitions.get((current.camera_id, candidate.camera_id))
            link_kind = ('SAME_CAMERA_REACQUISITION' if same_camera else
                         'CROSS_CAMERA_HANDOFF' if edge is not None and gap <= parameters.handoff_max_gap_us
                         else 'CROSS_CAMERA_REACQUISITION')
            reason = ('CURRENT_CAMERA_STILL_OBSERVED' if gap < 0 else
                      None if known_colors(current, timestamp).intersection(known_colors(candidate, timestamp))
                      else 'COLOR_NOT_COMPATIBLE')
            row = {'from_camera_id': current.camera_id, 'to_camera_id': candidate.camera_id,
                   'timestamp_us': timestamp, 'transition_id': edge if link_kind == 'CROSS_CAMERA_HANDOFF' else None,
                   'gap_us': gap, 'link_kind': link_kind,
                   'from_track_ref': current.track_ref, 'to_track_ref': candidate.track_ref,
                   'reason': reason, 'evidence_state': 'INFERRED', 'confidence': 'LOW',
                   'identity_verdict': 'UNCONFIRMED'}
            if reason is None and not same_camera:
                if local_return:
                    reason = 'WAITING_FOR_LOCAL_TRACK'
                elif cross_camera_gate is not None:
                    reason = cross_camera_gate(last, samples[candidate.track_ref][timestamp], edge)
                row['reason'] = reason
            elif reason is None and cross_camera_gate is not None and gap <= local_grace_us:
                # A short same-camera break is not a reason to adopt someone standing far from the last box.
                reason = cross_camera_gate(last, samples[candidate.track_ref][timestamp], None, same_camera=True)
                row['reason'] = reason
            audit.append(row)
            if reason is None:
                eligible.append((candidate, row))
            if decider is not None and (reason in (None, 'COLOR_NOT_COMPATIBLE') or agent_mode):
                considered.append({'track': candidate, 'row': row, 'eligible': reason is None,
                                   'graph_edge': edge is not None})
        agent_pick = None
        if decider is not None and current is not None and (eligible or agent_mode):
            choice, agent_audit = decider.handoff({
                'timestamp_us': timestamp, 'sample_interval_us': parameters.sample_interval_us,
                'current': current, 'current_colors': known_colors(current, timestamp),
                'considered': considered, 'transitions': transitions,
                'known_colors': known_colors, 'anchor': chain[anchor_at][0] if chain else None})
            if agent_audit is not None:
                audit.append(agent_audit)
            if agent_mode and choice is not None:
                pool = {c['track'].track_ref: c for c in considered}
                if choice[0] == 'SELECT' and choice[1] in pool:
                    picked = pool[choice[1]]
                    for c in considered:
                        if c is not picked and c['row']['reason'] is None:
                            c['row']['reason'] = 'AGENT_NOT_SELECTED'
                    if picked['row']['reason'] is not None:
                        picked['row']['rule_override'] = picked['row']['reason']
                        picked['row']['reason'] = None
                    eligible, agent_pick = [(picked['track'], picked['row'])], True
                else:                                  # WAIT (still here / not visible / nothing adoptable): stay lost
                    for c in considered:
                        if c['row']['reason'] is None:
                            c['row']['reason'] = 'AGENT_WAITING'
                    continue
            elif choice is not None:
                match = [e for e in eligible if choice[0] == 'SELECT' and e[0].track_ref == choice[1]]
                if not match:  # ABSTAIN (a SELECT of a non-eligible track cannot occur: wiring validates)
                    for _, row in eligible:
                        row['reason'] = 'AMBIGUOUS_HANDOFF' if len(eligible) > 1 else 'AGENT_REJECTED_HANDOFF'
                    continue
                for _, row in eligible:
                    if row is not match[0][1]:
                        row['reason'] = 'AGENT_NOT_SELECTED'
                eligible, agent_pick = match, True
        if len(eligible) > 1:
            if current is None:
                audit.append({'reason': 'AMBIGUOUS_FIRST_SEED', 'timestamp_us': timestamp,
                              'identity_verdict': 'UNCONFIRMED'})
            else:
                for _, row in eligible:
                    row['reason'] = 'AMBIGUOUS_HANDOFF'
            continue
        if eligible:
            current, row = eligible[0]
            chain.append((current, timestamp))
            if row is not None:
                row['reason'] = 'AGENT_ASSOCIATION_HYPOTHESIS' if agent_pick else 'DEMO_ASSOCIATION_HYPOTHESIS'
                events.append(dict(row, first_grid_as_of_us=timestamp + parameters.sample_interval_us))
    sightings = []
    for i, (track, start) in enumerate(chain):
        cutoff = chain[i + 1][1] if i + 1 < len(chain) else as_of_us
        rejected = set()
        if decider is not None:
            window = [o for o in track.observations if start <= o.timestamp_us < cutoff]
            for first, last in _continuation_runs(window):
                choice, agent_audit = decider.continuation({
                    'track': track, 'run': window[first:last + 1], 'sample_interval_us': parameters.sample_interval_us,
                    'segment_end_us': min(window[last].timestamp_us + parameters.sample_interval_us, cutoff, as_of_us),
                    'known_colors': known_colors})
                if agent_audit is not None:
                    audit.append(agent_audit)
                if choice == 'REJECT':
                    rejected.update(o.timestamp_us for o in window[first:last + 1])
        for obs in track.observations:
            if not start <= obs.timestamp_us < cutoff or obs.timestamp_us in rejected:
                continue
            end = min(obs.timestamp_us + parameters.sample_interval_us, cutoff, as_of_us)
            if obs.evidence_kind == 'BOX_CONTINUATION':
                audit.append({'camera_id': track.camera_id, 'timestamp_us': obs.timestamp_us,
                              'track_ref': track.track_ref, 'observation_id': obs.observation_id,
                              'reason': 'BOX_CONTINUATION', 'evidence_kind': obs.evidence_kind,
                              'class_label': obs.class_label, 'color_verdict': 'NOT_EVALUATED',
                              'identity_verdict': 'UNCONFIRMED'})
            if (sightings and sightings[-1]['camera_id'] == track.camera_id
                    and sightings[-1]['range_us'][1] == obs.timestamp_us
                    and sightings[-1]['track_ref'] == track.track_ref):
                sightings[-1]['range_us'][1] = end
                sightings[-1]['observation_ids'].append(obs.observation_id)
            else:
                sightings.append({'camera_id': track.camera_id, 'range_us': [obs.timestamp_us, end],
                                  'evidence_state': 'OBSERVED', 'observation_ids': [obs.observation_id],
                                  'track_ref': track.track_ref,
                                  'link_kind': events[i - 1]['link_kind'] if i else 'LOCAL_SEED'})
    # D150: simultaneous camera-local evidence must survive a single-view choice.
    # A local candidate is explicitly unassociated; retaining its boxes is not an
    # identity merge. The selected chain alone drives causal single-view playback.
    selected = {(s['track_ref'], oid) for s in sightings for oid in s['observation_ids']}
    selected_links = {s['track_ref']: s['link_kind'] for s in sightings}
    if chain:
        anchor, first_time = chain[anchor_at]
        anchor_colors = known_colors(anchor, first_time)
        first_time = chain[0][1]
        all_sightings = []
        in_chain = {t.track_ref for t, _ in chain}   # F3: a track the Agent adopted over the colour gate stays (rule-only: same set)
        for track in available:
            seed = track.observations[0]
            initial_selection = start_with_manual and track is manual_track
            if (seed.timestamp_us < first_time and not initial_selection
                    or not seed.colors.intersection(anchor_colors) and track.track_ref not in in_chain):
                continue
            for obs in track.observations:
                if initial_selection and obs.timestamp_us < first_time:
                    continue
                chosen = (track.track_ref, obs.observation_id) in selected
                if obs.evidence_kind == 'BOX_CONTINUATION' and not chosen:
                    audit.append({'camera_id': track.camera_id, 'timestamp_us': obs.timestamp_us,
                                  'track_ref': track.track_ref, 'observation_id': obs.observation_id,
                                  'reason': 'BOX_CONTINUATION', 'evidence_kind': obs.evidence_kind,
                                  'class_label': obs.class_label, 'color_verdict': 'NOT_EVALUATED',
                                  'identity_verdict': 'UNCONFIRMED'})
                end = min(obs.timestamp_us + parameters.sample_interval_us, as_of_us)
                if (all_sightings and all_sightings[-1]['track_ref'] == track.track_ref
                        and all_sightings[-1]['selected_for_single_view'] == chosen
                        and all_sightings[-1]['range_us'][1] == obs.timestamp_us):
                    all_sightings[-1]['range_us'][1] = end
                    all_sightings[-1]['observation_ids'].append(obs.observation_id)
                else:
                    all_sightings.append({'camera_id': track.camera_id, 'range_us': [obs.timestamp_us, end],
                        'evidence_state': 'OBSERVED', 'observation_ids': [obs.observation_id],
                        'track_ref': track.track_ref, 'link_kind': selected_links.get(track.track_ref, 'LOCAL_SEED') if chosen else 'LOCAL_SEED',
                        'selected_for_single_view': chosen,
                        'association_state': 'SELECTED_HYPOTHESIS' if chosen else 'UNASSOCIATED_LOCAL_CANDIDATE'})
        sightings = sorted(all_sightings, key=lambda item: (item['range_us'][0], item['camera_id'], item['track_ref']))
    return sightings, events, audit


def response(tracks, transitions, *, as_of_us, parameters, clock_mapping_sha256, decider=None, manual=None,
             start_with_manual=False, cross_camera_gate=None, local_grace_us=0):
    sightings, events, audit = associate(tracks, transitions, as_of_us=as_of_us, parameters=parameters,
                                         decider=decider, manual=manual, start_with_manual=start_with_manual,
                                         cross_camera_gate=cross_camera_gate, local_grace_us=local_grace_us)
    single = single_view_sequence([s for s in sightings if s.get('selected_for_single_view', True)],
                                  as_of_us=as_of_us, bridge_gap_us=0 if local_grace_us else 600_000)
    status = 'NO_SIGHTING' if not single else 'LOST' if single[-1]['kind'] == 'LOST' else 'TRACKING'
    cameras = {}
    for item in sightings:
        camera = cameras.setdefault(item['camera_id'], {'camera_id': item['camera_id'],
                                    'first_us': item['range_us'][0], 'last_us': item['range_us'][1]})
        camera['last_us'] = max(camera['last_us'], item['range_us'][1])
    result = {'schema_version': 'q-core.track-response.v1', 'status': status,
              'reasons': ['DEMO_DEFAULT', 'GRAPH_NOT_APPROVED', 'ASSOCIATION_IDENTITY_UNCONFIRMED'],
              'as_of_us': as_of_us,
              'resolved_time': {'kind': 'PLAYBACK_NOW', 'source_range_us': [0, as_of_us],
                                'clock_mapping_sha256': clock_mapping_sha256},
              'sightings': sightings, 'association_audit': audit, 'multi_view': sorted(cameras.values(), key=lambda c: (c['first_us'], c['camera_id'])),
              'single_view': single,
              'blind': {'status': 'UNAVAILABLE', 'reason': 'PREDICTION_UNAVAILABLE', 'estimate': None}
                       if single and single[-1]['kind'] in {'GAP', 'LOST'} else None,
              'identity_verdict': 'UNCONFIRMED', 'physical_navigation': 'UNKNOWN'}
    if any(event['link_kind'] == 'SAME_CAMERA_REACQUISITION' for event in events):
        result['reasons'].append('SAME_CAMERA_REACQUISITION')
    if any(row['reason'].startswith('AMBIGUOUS') for row in audit):
        result['reasons'].append('ASSOCIATION_AMBIGUOUS')
    return result, events, audit


def declared_wall(clock, timestamp_us):
    if clock['timezone'] != 'Asia/Taipei' or clock['rate'] != 1 or clock['t0_us'] != 0:
        raise ValueError('DECLARED_CLOCK_UNSUPPORTED')
    origin = datetime.fromisoformat(clock['wall_origin'])
    if origin.utcoffset() != timedelta(hours=8):
        raise ValueError('DECLARED_CLOCK_OFFSET')
    return (origin + timedelta(microseconds=timestamp_us)).isoformat(timespec='microseconds')
