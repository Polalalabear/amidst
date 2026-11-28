"""E8 adoption-time replay, SMOKE with recorded r1 answers (#780). INFERENCE SIDE: no Ground Truth, no model, no network.

  python scripts/evaluation/e8_handoff_replay_check.py --pack <e8-colab-pack dir> --r1 <r1 run dir> --out <dir>

Replays the r1 zero-latency ``B1+laya_typed@L2`` answers through the new IMMEDIATE-RERUN policy. Because that policy must behave
exactly like the r1 group, every case's rows must equal the r1 rows and every logged answer must be consumed at the same tick
(exit 1 otherwise). Writes the replayed group as a checkpoint under ``<out>/checkpoints/`` so that ``e8_handoff_gate.py
--attribution`` can read the ``adoption`` audit fields.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from amidst.evaluation import e8_colab_run as RUN  # noqa: E402
from amidst.evaluation.e7_colab_runtime import save_group_checkpoint  # noqa: E402

R1_GROUP = f'B1+{RUN.HANDOFF_MODEL}@{RUN.HANDOFF_LEVEL}'
GRAPH = ROOT / 'configs' / 'q1q5' / 'graphs' / 'r004' / 'camera_graph_v3.json'


def recorded_ask(log: list[dict]):
    """request -> the answer r1 recorded at that tick; the option letter is recovered from the recorded (camera, detection)."""
    by_tick = {e['tick']: e for e in log}

    def ask(req):
        e = by_tick.get(req['tick'])
        if e is None:
            raise RuntimeError(f"NO_RECORDED_ANSWER {req['request_id']}")
        if e['answer'] is None:
            return None, e['error'], e['latency_s']
        if e['answer'] != 'SELECT':
            return {'answer': e['answer'], 'option': None}, None, e['latency_s']
        shown = (e['display']['camera_id'], e['display']['detection_id'])
        key = next((o['key'] for o in req['options'] if (o['camera_id'], o['detection_id']) == shown), None)
        if key is None:
            raise RuntimeError(f"RECORDED_OPTION_NOT_OFFERED {req['request_id']} {shown}")
        return {'answer': 'SELECT', 'option': key}, None, e['latency_s']
    return ask


def check(pack: dict, graph: dict, r1_blogs: dict) -> tuple[dict, list[dict]]:
    """-> (replayed blogs, mismatches)."""
    group, policy = RUN.HANDOFF_GROUPS[0]
    blogs, bad = {}, []
    for cid in pack['cases']:
        old = r1_blogs[cid]
        new = RUN.part2_blog(pack, graph, cid, group, recorded_ask(old['e8']['log']), RUN.HANDOFF_LEVEL, 'ZERO_LATENCY', policy)
        blogs[cid] = new
        same_log = [{k: v for k, v in e.items() if k != 'adoption'} for e in new['e8']['log']] == old['e8']['log']
        if new['rows'] != old['rows'] or not same_log:
            bad.append({'case_id': cid, 'rows_equal': new['rows'] == old['rows'], 'log_equal': same_log})
    return blogs, bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True)
    ap.add_argument('--r1', type=Path, required=True, help='extracted r1 run folder (holds checkpoints/)')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    pack = RUN.load_pack(a.pack)
    doc = json.loads((a.r1 / 'checkpoints' / f'{R1_GROUP}__part2_ZERO_LATENCY.json').read_text())
    blogs, bad = check(pack, json.loads(GRAPH.read_text()), doc['result']['blogs'])
    group, policy = RUN.HANDOFF_GROUPS[0]
    summary = RUN.adoption_summary(blogs)
    save_group_checkpoint(a.out, group, 'part2_ZERO_LATENCY',
                          {'group': group, 'level': RUN.HANDOFF_LEVEL, 'latency': 'ZERO_LATENCY', 'adoption_policy': policy,
                           'blogs': blogs, 'summary': summary, 'answers': 'RECORDED_R1_NOT_A_MODEL_RUN'}, {'recorded': True})
    report = {'cases': len(blogs), 'rows': sum(len(b['rows']) for b in blogs.values()), 'mismatches': bad, 'summary': summary}
    print(json.dumps(report, indent=1, sort_keys=True))
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
