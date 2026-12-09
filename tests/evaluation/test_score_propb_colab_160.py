"""Unit tests for #939 PropB Colab 160-pair scoring denominators."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts/evaluation'))

import score_propb_colab_160 as S  # noqa: E402


def test_score_recs_denominators_with_timeout_and_cannot_tell():
    # Mirror Qwen 158/160 structure:
    # 120 T (107 SAME, 11 DIFFERENT, 2 ERROR timeout)
    # 40 non-T (19 SAME, 20 DIFFERENT, 1 CANNOT_TELL)
    recs: list[dict] = []
    labels: dict[str, str] = {}

    def add(pid: str, lbl: str, ans: str | None, p_same: float | None, conf: float | None = 0.9):
        labels[pid] = lbl
        recs.append({'pair_id': pid, 'answer': ans, 'confidence': conf, 'p_same': p_same, 'api_s': 1.2})

    for i in range(107):
        add(f'T_same_{i}', 'T', 'SAME', 0.9)
    for i in range(11):
        add(f'T_diff_{i}', 'T', 'DIFFERENT', 0.1)
    for i in range(2):
        add(f'T_err_{i}', 'T', None, None, None)
    for i in range(19):
        add(f'A_same_{i}', 'A', 'SAME', 0.9)
    for i in range(20):
        add(f'B_diff_{i}', 'B', 'DIFFERENT', 0.1)
    add('A_ct_0', 'A', 'CANNOT_TELL', 0.5, 0.5)

    res = S.score_recs(recs, labels, 0.0)
    assert res['n_total'] == 160
    assert res['n_valid'] == 158
    assert res['valid_rate'] == round(158 / 160, 4)
    assert res['answer_rate'] == round(157 / 158, 4)
    assert res['accuracy_decided'] == round(127 / 157, 4)
    assert res['accuracy_all_valid'] == round(127 / 158, 4)
    assert res['nonT_same_false_pos_rate'] == round(19 / 40, 4)


def test_qwen_jsonl_counts_match_summary_json():
    q_path = ROOT / 'report/tracker/data/propb-colab-160/qwen25vl_answers.jsonl'
    s_path = ROOT / 'report/tracker/data/propb-colab-160/summary.json'
    parsed = S.parse_qwen(q_path)
    summary = json.loads(s_path.read_text('utf-8'))['models']['ColabL4_Qwen2.5-VL-7B_image_1x']

    valid = [r for r in parsed if r['p_same'] is not None]
    decided = [r for r in valid if r['answer'] in ('SAME', 'DIFFERENT')]
    assert len(parsed) == summary['n_total'] == 160
    assert len(valid) == summary['n_valid'] == 158
    assert len(decided) == 157
    assert round(len(decided) / len(valid), 4) == summary['answer_rate']
