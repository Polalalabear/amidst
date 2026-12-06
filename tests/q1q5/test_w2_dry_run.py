"""Exercise the W2 dry-run CLI without loading scene assets or model transports."""

import argparse
import ast
import sys
from pathlib import Path
from types import SimpleNamespace


def test_w2_dry_run_reports_known_subtotal_and_unestimated_arms(monkeypatch, capsys):
    script = Path(__file__).resolve().parents[2] / 'scripts/run_w2_agent.py'
    module = ast.parse(script.read_text(encoding='utf-8'))
    declarations = [
        node for node in module.body
        if (isinstance(node, ast.FunctionDef) and node.name in {'cmd_dry', 'main'})
        or (isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == 'GROUPS' for target in node.targets
        ))
    ]

    def unexpected_command(*args, **kwargs):
        raise AssertionError('only the offline estimate may run')

    namespace = {
        'argparse': argparse,
        'MODEL': 'synthetic-model',
        'PRICES': {'synthetic-model': (100.0, 200.0)},
        'rv': SimpleNamespace(load_events=lambda: {'SYN_A': [0], 'SYN_B': [0, 1]}),
        'Ctx': lambda event: SimpleNamespace(ev=event),
        'decision_ticks': lambda event: event,
        'cmd_scene': unexpected_command,
        'cmd_call': unexpected_command,
        'cmd_cache': unexpected_command,
        'cmd_score': unexpected_command,
        'cmd_cache_report': unexpected_command,
    }
    exec(compile(ast.Module(body=declarations, type_ignores=[]), str(script), 'exec'), namespace)
    monkeypatch.setattr(sys, 'argv', [str(script), 'dry-run', '--k', '2'])

    assert namespace['main']() is None
    result = capsys.readouterr()
    assert result.err == ''
    assert result.out.splitlines() == [
        'A calls 6 est USD 2.88',
        'B calls 6 est USD 1.32',
        'C calls 6 est USD 2.28',
        'A2 decision points 6 UNESTIMATED',
        'C2 decision points 6 UNESTIMATED',
        "ESTIMATED SUBTOTAL (A, B, C) USD 6.48 (rough, cached share assumed 50%) {'SYN_A': 1, 'SYN_B': 2}",
        'Planning estimate only. D520 paid subcommands remain suspended.',
    ]
