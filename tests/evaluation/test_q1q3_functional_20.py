import hashlib
import json
import sys
from types import SimpleNamespace

import pytest

from scripts.verification import q1q3_functional_20 as runner


@pytest.mark.parametrize(
    "run_limit, has_matches, expect_retrieval, expected_summary, exit_code",
    [
        (0, True, True, (12, 0, 12, "NOT_EVALUATED"), 1),
        (1, True, True, (12, 1, 11, "PARTIAL"), 0),
        (12, True, True, (12, 12, 0, "COMPLETE"), 0),
        (12, False, True, (12, 12, 0, "COMPLETE"), 0),
        (0, False, False, (0, 0, 0, "NOT_EVALUATED"), 0),
    ],
    ids=["zero-executed", "partial", "complete", "no-matches", "none-expected"],
)
def test_functional_20_reports_retrieval_coverage(
    monkeypatch, tmp_path, run_limit, has_matches, expect_retrieval, expected_summary, exit_code,
):
    pins = {
        "run_id": "SYN_RUN",
        "scene_id": "SYN_SCENE",
        "index_sha256": "SYN_INDEX",
        "clock_sha256": "SYN_CLOCK",
        "parameter_sha256": "SYN_PARAMS",
    }
    questions = runner.questions()
    segments = {'SYN_CAM': [[0, 200_000]]} if has_matches else {}
    for q in questions:
        if not expect_retrieval:
            q.update(expected_status='NEEDS_CLARIFICATION', intent=None)
        if q['intent']:
            q['expected_retrieval'] = {
                'camera_time_segments_us': segments, 'candidate_count': 0,
                'candidate_keys_sha256': hashlib.sha256(b'[]').hexdigest(),
            }
    intended_queries = [q['text'] for q in questions if q['intent']]
    runnable = set(intended_queries[:run_limit])
    by_text = {q['text']: q for q in questions}
    actions = []

    def call(action, payload):
        if action == 'session':
            return {'session_ref': 'SYN_SESSION'}
        if action == 'q3_parse':
            assert payload['parser_mode'] == 'RULE_ONLY'
            q = by_text[payload['text']]
            if q['text'] not in runnable:
                return {'status': q['expected_status'] if not q['intent'] else 'NEEDS_CLARIFICATION'}
            condition = {
                'class_label': q['class_label'],
                'color': {'label': q['color']} if q['color'] else None,
            }
            field = 'condition' if q['intent'] == 'Q1' else 'seed'
            return {
                'status': 'PARSED',
                'output_sha256': 'SYN_PARSE',
                'structured_query': {
                    field: condition,
                    'schema_version': f"q-demo.{q['intent'].lower()}-request.v1",
                    'camera_ids': q['camera_ids'],
                },
            }
        assert payload['parse_response_ref'] == 'SYN_PARSE'
        actions.append(action)
        if action == 'q1_camera_search':
            return {'results': [
                {'camera_id': cam, 'matched_segments': [{'range_us': span} for span in spans]}
                for cam, spans in segments.items()
            ]}
        assert action == 'q2_seed_candidates'
        return {'candidates': []}

    key = tmp_path / 'key.json'
    key.write_text(json.dumps({**pins, 'questions': questions}), encoding='utf-8')
    original = key.read_bytes()
    out = tmp_path / 'result.json'
    binding = SimpleNamespace(**pins)
    monkeypatch.setattr(runner, 'app_and_run', lambda *_: (
        SimpleNamespace(call=call), SimpleNamespace(catalog=pins, bindings=binding)))
    monkeypatch.setattr(sys, 'argv', [
        'q1q3_functional_20.py', 'run',
        '--evidence', str(tmp_path), '--owned', str(tmp_path),
        '--state', str(tmp_path / 'state'), '--key', str(key), '--out', str(out),
    ])

    result_code = runner.main()
    report = json.loads(out.read_text(encoding='utf-8'))
    summary = report['summary']
    assert (summary['retrieval_expected_n'], summary['retrieval_n'], summary['retrieval_skipped_n'],
            summary['retrieval_status']) == expected_summary
    assert len(actions) == summary['retrieval_pass'] == summary['retrieval_n']
    assert summary['parse_n'] == 20
    assert len(report['questions']) == 20
    assert summary['camera_time_tp'] == (actions.count('q1_camera_search') if has_matches else 0)
    assert summary['camera_time_fp'] == summary['camera_time_fn'] == 0
    accuracy = 1.0 if summary['camera_time_tp'] else None
    assert summary['precision'] == summary['recall'] == accuracy
    assert key.read_bytes() == original
    assert result_code == exit_code
