"""Read-only display of source-pinned E6-S03 tracker outputs and synthetic RGB."""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from amidst.q1q5.p1_workbench import local, require

CASE = 'E6-S03'
CLOCK = 'live-E6-S03-5hz-v1'
TICK_US = 200_000
TICKS = 150
SIZE = (320, 180)
CAMERAS = ('CAM_BRANCH', 'CAM_ENTRY', 'CAM_EXT_CAR', 'CAM_EXT_CLEAR', 'CAM_R101_IN', 'CAM_W1', 'CAM_W2', 'CAM_WIDE')
WIRE = 'e6-formal-20261127/E6-S03.replay1.wire.json'
WIRE_SHA = 'df18feb5dc334da5b88c20b6d048692b8a92abafe583d67d614cb67ac281bd42'
RGB_INDEX_SHA = 'eb1c8ac5a5abb9169c41d120bcc179b20b8db4053da7dd1573bcb872d7316bfa'
B1_FILE = 'e8-pack-20261128/pack/part2/b1_frozen/E6-S03.json'
B1_SHA = '7abfb540672ff61c98fb63d0b95f829a3ff749584c3e0945e89be58333a61dfe'
REID_FILE = 'tracker-n3-reid-20261201/arms/N3-L/E6-S03.rows.json'
REID_SHA = '4ccbbf6e49587e46a9763d601d9196040729e37a362774ce3a029f4e783c5b84'
OPENAI_FILE = 'openai-full-950/E6-S03-replay-v1.json'
OPENAI_SHA = 'f99b8c0075900afb7a319bf17dd00adbc819d14e5e5418b9dbabd0cbce545f04'
OPENAI_ARMS = {
    'calibrated-tau0.2': 'c540410ddd9d4bebf593d307bec2635b138d8de9faf73c43efb6d210f611f0d4',
    'calibrated-dt-tau0.2': 'f49954b614477c193f0d4172b457c09f82beeb70eada36aa140a97ba29dac803',
}
OPENAI_NAMES = {'calibrated-tau0.2': 'OpenAI 低延遲校準', 'calibrated-dt-tau0.2': 'OpenAI 低延遲校準＋DT'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned_json(root, rel, sha):
    raw = local(root, rel).read_bytes()
    require(digest(raw) == sha, 'RESEARCH_SOURCE_PIN_MISMATCH')
    return json.loads(raw)


def project(rows):
    require([row['tick'] for row in rows] == list(range(TICKS)), 'RESEARCH_OUTPUT_CLOCK')
    result = []
    for row in rows:
        tracking = row['tracking']
        camera = tracking['active_cam']
        state = tracking['state']
        require(state in {'TRACKING', 'LOST', 'SEARCHING'} and (camera is None or camera in CAMERAS), 'RESEARCH_OUTPUT_STATE')
        showing = state == 'TRACKING' and not tracking['lost_ticks'] and tracking['est_xy'] is not None
        box = tracking['box'] if showing and camera else None
        if box is not None:
            require(isinstance(box, list) and len(box) == 4 and all(
                type(x) in (int, float) and math.isfinite(x) for x in box
            ) and box[0] < box[2] and box[1] < box[3], 'RESEARCH_OUTPUT_BOX')
        decision = row.get('decision_source')
        result.append({'camera': camera if showing else None, 'state': state, 'box': box,
                       'decision': decision if decision in {'RULE_ONLY', 'N1_JOINT'} else 'UNKNOWN'})
    return result


def changes(rows):
    previous = (None, 'NO_OUTPUT')
    events = []
    for tick, row in enumerate(rows):
        camera = row['camera']
        kind = 'NO_OUTPUT' if camera is None else 'NO_BOX' if row['box'] is None else 'BOX'
        current = (camera, kind)
        if current != previous:
            events.append({'tick': tick, 'camera': camera, 'kind': kind})
        previous = current
    return events


@dataclass(frozen=True)
class Frame:
    path: Path
    sha256: str
    size: int

    def payload(self):
        raw = self.path.read_bytes()
        require(len(raw) == self.size and digest(raw) == self.sha256 and raw.startswith(b'\xff\xd8\xff'),
                'RESEARCH_FRAME_PIN_MISMATCH')
        return {'source_sha256': self.sha256, 'data_url': 'data:image/jpeg;base64,' + base64.b64encode(raw).decode('ascii')}


def frame_index(root, wire):
    require([sample['tick'] for sample in wire] == list(range(TICKS + 1)), 'RESEARCH_RGB_CLOCK')
    frames = {}
    for sample in wire[:-1]:
        tick = sample['tick']
        require(sorted(frame['cam'] for frame in sample['frames']) == sorted(CAMERAS), 'RESEARCH_RGB_CAMERA_GRID')
        for frame in sample['frames']:
            camera = frame['cam']
            rel = f'pixels/{CASE}/{tick:05d}-{camera}.jpg'
            require(frame['path'] == rel and isinstance(frame['sha256'], str)
                    and re.fullmatch(r'[0-9a-f]{64}', frame['sha256'])
                    and type(frame['bytes']) is int and 0 < frame['bytes'] <= 1_000_000, 'RESEARCH_RGB_FRAME_SCOPE')
            frames[tick, camera] = Frame(local(root, rel), frame['sha256'], frame['bytes'])
    return frames


class ResearchReplay:
    def __init__(self, evidence):
        root = evidence.resolve(strict=True)
        b1 = pinned_json(root, B1_FILE, B1_SHA)
        reid = pinned_json(root, REID_FILE, REID_SHA)
        require(b1['case_id'] == reid['case_id'] == CASE and b1['identity'] == reid['identity'] == 'UNCONFIRMED'
                and b1['tick_us'] == TICK_US and tuple(b1['size']) == SIZE, 'RESEARCH_OUTPUT_SCOPE')
        require(b1['inputs']['rgb_index_sha256'] == RGB_INDEX_SHA, 'RESEARCH_RGB_BINDING')
        self.arms = {
            'b1': ({'label': 'Baseline', 'timing': '既有規則凍結輸出', 'source_sha256': B1_SHA}, project(b1['rows'])),
            'n3-l': ({'label': 'N3-L', 'timing': 'OpenAI N5 實答／量測到達時序／離線閉迴路重播',
                      'source_sha256': REID_SHA}, project(reid['rows'])),
        }
        self.openai_status = 'MISSING'
        if (root / OPENAI_FILE).is_file():
            opened = pinned_json(root, OPENAI_FILE, OPENAI_SHA)
            require(opened['schema'] == 'amidst.tracker-openai-full-950.replay.v1' and opened['case_id'] == CASE
                    and opened['clock_id'] == CLOCK and opened['tick_us'] == TICK_US
                    and opened['tick_origin'] == 'source_segment_start' and opened['latency_mode'] == 'measured'
                    and opened['identity'] == 'UNCONFIRMED' and opened['model'] == 'gpt-6.1-terra'
                    and opened['timing_source'] == 'recorded_api_response_on_offline_replay'
                    and opened['sources']['b1_rows_source_sha256'] == B1_SHA
                    and opened['sources']['case_inputs']['rgb_index_sha256'] == RGB_INDEX_SHA,
                    'RESEARCH_OPENAI_SCOPE')
            for arm, pin in OPENAI_ARMS.items():
                data = opened['arms'][arm]
                require(data['rows_sha256'] == pin, 'RESEARCH_OPENAI_OUTPUT_PIN')
                self.arms[arm] = ({'label': OPENAI_NAMES[arm], 'timing': 'gpt-6.1-terra 實答／量測到達時序／離線閉迴路重播',
                                   'source_sha256': OPENAI_SHA, 'rows_sha256': pin}, project(data['rows']))
            self.openai_status = 'READY'
        self.frames = frame_index(local(root, 'e6-formal-20261127'), pinned_json(root, WIRE, WIRE_SHA))

    def read_files(self):
        return (frame.path for frame in self.frames.values())

    def catalog(self):
        return {'case_id': CASE, 'run_id': CASE, 'clock_id': CLOCK, 'tick_us': TICK_US, 'ticks': TICKS, 'size': SIZE,
                'identity': 'UNCONFIRMED', 'rgb_index_sha256': RGB_INDEX_SHA, 'openai': self.openai_status,
                'arms': {key: {**meta, 'changes': changes(rows)} for key, (meta, rows) in self.arms.items()}}

    def at_tick(self, tick, variant):
        require(type(tick) is int and 0 <= tick < TICKS and isinstance(variant, str)
                and variant in self.arms and variant != 'b1', 'RESEARCH_REQUEST_SCOPE')
        rows = {arm: self.arms[arm][1][tick] for arm in ('b1', variant)}
        frames = {}
        for camera in {row['camera'] for row in rows.values()} - {None}:
            try:
                frames[camera] = {'status': 'READY', **self.frames[tick, camera].payload()}
            except (ValueError, OSError):
                frames[camera] = {'status': 'MISSING'}
        return {'case_id': CASE, 'clock_id': CLOCK, 'tick': tick, 'time_us': tick * TICK_US, 'rows': rows, 'frames': frames}
