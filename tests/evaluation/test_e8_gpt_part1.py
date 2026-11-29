"""E8 GPT adapter tests use the real ApiGuard with a fake Responses opener."""
import base64
import hashlib
import io
import json
from types import SimpleNamespace

import pytest

from test_e8_requests import e7_row, req
import e8_gpt_part1 as GPT
from e8_score_run import load_checkpoints


def test_both_parsers_and_manifest_only_image(tmp_path):
    root = tmp_path / 'pack'
    rel = 'part1/ref/E3-X1.jpg'
    image = root / rel
    image.parent.mkdir(parents=True)
    jpeg = b'\xff\xd8\xff\xd9'
    image.write_bytes(jpeg)
    pack = GPT.FrozenPack.__new__(GPT.FrozenPack)
    pack.root = root
    pack.files = {rel: hashlib.sha256(jpeg).hexdigest()}
    l4 = req('L4', image_refs={'reference': rel, 'frames': {}})
    pack.groups = {('L0', 'p0'): [req('L0', e7_row=e7_row())], ('L4', 'p0'): [l4]}
    sent = []

    def opener(request, *, timeout):
        body = json.loads(request.data)
        sent.append(body)
        text = '{"answer":"UNCERTAIN"}' if body['max_output_tokens'] == 256 else '{"answer":"KEEP","confidence":"low","option":null}'
        return io.BytesIO(json.dumps({'id': 'resp_frozen_fake', 'status': 'completed',
                                     'output': [{'content': [{'type': 'output_text', 'text': text}]}],
                                     'usage': {'input_tokens': 10, 'output_tokens': 3}}).encode())

    output = tmp_path / 'out'
    transport, guard = GPT.guarded_transport(10, output / 'ledger', 10, env={'OPENAI_API_KEY': 'fake'}, opener=opener)
    estimates = GPT.dry_run(pack, guard.config)
    assert estimates[('L4', 'p0')][1] == 1 and sent == [] and not guard.ledger_path.exists()
    for key in pack.groups:
        checkpoint = GPT.execute_group(pack, key, output, {'test': True}, transport, pace_seconds=0)
        row, = json.loads(checkpoint.read_text())['result']['records']
        assert row['answer'] == 'KEEP' and row['error'] is None
        assert row['response_id'] == 'resp_frozen_fake' and row['response_text']
        GPT.execute_group(pack, key, output, {'test': True}, transport, pace_seconds=0)
    assert len(sent) == 2
    assert [body['max_output_tokens'] for body in sent] == [256, 1024]
    assert all(body['reasoning'] == {'effort': 'medium'} and 'temperature' not in body and 'seed' not in body for body in sent)
    images = [p for m in sent[1]['input'] for p in m['content'] if p['type'] == 'input_image']
    assert images == [{'type': 'input_image', 'detail': 'high', 'image_url': 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode()}]
    for denied in ('../../gt-boxes/source.jpg', 'part1/ref/unlisted.jpg', 'part1/ref/../ref/E3-X1.jpg', 'gt-boxes/private.jpg'):
        with pytest.raises(ValueError):
            GPT.body_of(pack, None, 'text', [('candidate', denied)], 'L4', include_bytes=True)
    image.write_bytes(jpeg + b'mutated')
    with pytest.raises(ValueError, match='PACK_SHA_MISMATCH'):
        GPT.body_of(pack, None, 'text', [('candidate', rel)], 'L4', include_bytes=True)
    assert len(guard.ledger_path.read_text().splitlines()) == 2
    records, part2 = load_checkpoints([output])
    assert len(records) == 2 and {r['level'] for r in records} == {'L0', 'L4'} and not part2


def test_pending_attempt_blocks_retry(tmp_path):
    pack = SimpleNamespace(groups={('L1', 'p0'): [req('L1')]})
    calls = []

    def missing_response(body):
        calls.append(body)
        raise ConnectionError('lost after send')

    with pytest.raises(ConnectionError):
        GPT.execute_group(pack, ('L1', 'p0'), tmp_path, {}, missing_response, pace_seconds=0)
    with pytest.raises(RuntimeError, match='UNRESOLVED_OR_MISMATCHED_ATTEMPT'):
        GPT.execute_group(pack, ('L1', 'p0'), tmp_path, {}, missing_response, pace_seconds=0)
    assert len(calls) == 1


@pytest.mark.parametrize('actual,remaining', [(2.1, 1), (2, 8.001)])
def test_l4_pilot_stops_on_either_limit(actual, remaining):
    with pytest.raises(RuntimeError, match='L4_P0_COST_REVIEW_REQUIRED'):
        GPT.pilot_projection(actual, 1, remaining)
    assert GPT.pilot_projection(2, 1, 8) == 10


@pytest.mark.parametrize('format_invalid', [False, True])
def test_l4_pilot_checks_format_before_continuing(tmp_path, format_invalid):
    valid = '{"answer":"KEEP","confidence":"low","option":null}'
    requests = [{**req('L4', image_refs={'reference': None, 'frames': {}}), 'request_id': f'req-{i}'}
                for i in range(10)]
    pack = SimpleNamespace(groups={GPT.PILOT: requests})
    sent = []

    def opener(request, *, timeout):
        sent.append(request)
        index = len(sent) - 1
        status = 'incomplete' if index == 0 else 'completed'
        text = 'not JSON' if index == 1 and format_invalid else valid
        return io.BytesIO(json.dumps({
            'id': f'resp_{index}', 'status': status,
            'output': [{'content': [{'type': 'output_text', 'text': text}]}],
            'usage': {'input_tokens': 10, 'output_tokens': 3},
        }).encode())

    transport, _ = GPT.guarded_transport(10, tmp_path / 'ledger', 10, env={'OPENAI_API_KEY': 'fake'}, opener=opener)
    checkpoint = GPT.execute_group(pack, GPT.PILOT, tmp_path, {'test': True}, transport, pace_seconds=0)
    if format_invalid:
        with pytest.raises(RuntimeError, match='L4_P0_FORMAT_REVIEW_REQUIRED'):
            GPT.validate_pilot(checkpoint, tmp_path, 0, 1, 2)
    else:
        GPT.validate_pilot(checkpoint, tmp_path, 0, 1, 2)
    receipt = json.loads((tmp_path / 'L4_P0_PILOT.json').read_text())
    assert receipt['format_failures'] == (2 if format_invalid else 1)
    assert receipt['format_max_failure_rate'] == 0.10
    GPT.execute_group(pack, GPT.PILOT, tmp_path, {'test': True}, transport, pace_seconds=0)
    assert len(sent) == 10



def test_offline_precheck_reports_over_run_cap(tmp_path):
    baseline = tmp_path / 'baseline.json'
    baseline.write_text(json.dumps({
        'actual_total_usd': 48.22, 'cap_usd': 90, 'effective_at': '2026-11-27T13:30:00Z',
    }))
    estimates = {('L1', 'p0'): ({'a': 6}, 0), ('L2', 'p0'): ({'b': 6}, 0)}
    args = (tmp_path, estimates, baseline, [], {})
    receipt = GPT.precheck(*args, estimate_only=True)
    assert receipt['est_usd'] == 12
    assert receipt['run_cap_exceeded']
    with pytest.raises(SystemExit, match='ESTIMATE_OVER_MAX_USD'):
        GPT.precheck(*args)
