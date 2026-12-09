"""Inspect E6 GT window fields or E8 checkpoint collisions, reporting metadata to stdout."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from check_e6_data_separation import DEFAULT_FPS_HZ, WINDOW_S, _extract_gt_ticks_by_index


def e6_window_findings(ticks: dict, start: int, target_id: str) -> list[dict]:
    findings = []
    for tick in range(start, start + round(WINDOW_S * DEFAULT_FPS_HZ)):
        row = ticks.get(tick)
        if row is None:
            findings.append({'tick': tick, 'code': 'MISSING_TICK'})
            continue
        actors = row.get('actors')
        if not isinstance(actors, list):
            findings.append({'tick': tick, 'code': 'INVALID_ACTORS' if 'actors' in row else 'MISSING_ACTORS'})
            continue
        targets = [a for a in actors if isinstance(a, dict) and a.get('id') == target_id]
        if len(targets) != 1:
            findings.append({'tick': tick, 'code': 'DUPLICATE_TARGET' if targets else 'MISSING_TARGET'})
            continue
        target = targets[0]
        if 'present' not in target:
            findings.append({'tick': tick, 'code': 'MISSING_PRESENT'})
        elif type(target['present']) is not bool:
            findings.append({'tick': tick, 'code': 'INVALID_PRESENT'})
        if 'gt_visible' not in target:
            findings.append({'tick': tick, 'code': 'MISSING_GT_VISIBLE'})
        else:
            visible = target['gt_visible']
            if not isinstance(visible, list) or any(not isinstance(c, str) or not c.strip() for c in visible):
                findings.append({'tick': tick, 'code': 'INVALID_GT_VISIBLE'})
            elif target.get('present') is False and visible:
                # prereg truth table: a not-present target cannot be visible on any camera
                findings.append({'tick': tick, 'code': 'CONTRADICTORY_PRESENT_GT_VISIBLE'})
    return findings


def inspect_e6(gt: Path, expected_sha256: str, starts: list[int], target: str) -> dict:
    report = {'check': 'E6_GT_WINDOW_FIELDS', 'errors': [], 'windows': []}
    try:
        raw = gt.read_bytes()
    except OSError:
        report['errors'].append('GT_UNREADABLE')
        return report
    digest = hashlib.sha256(raw).hexdigest()
    report['gt_sha256'] = digest
    if digest != expected_sha256:
        report['errors'].append('GT_PIN_MISMATCH')
        return report
    try:
        document = json.loads(raw)
    except (UnicodeError, ValueError):
        report['errors'].append('GT_INVALID_JSON')
        return report
    ticks = _extract_gt_ticks_by_index(document, 'input', report['errors'])
    if ticks is not None:
        report['windows'] = [{'start_tick': start, 'findings': e6_window_findings(ticks, start, target)}
                             for start in sorted(set(starts))]
    return report


def inspect_e8(roots: list[Path]) -> dict:
    from e8_score_run import iter_checkpoint_files

    errors = []
    files = defaultdict(list)
    for number, root in enumerate(roots, start=1):
        if not root.is_dir():
            errors.append({'root': number, 'code': 'RUN_DIRECTORY_REQUIRED'})
            continue
        candidates = list(iter_checkpoint_files(root))
        if not candidates:
            errors.append({'root': number, 'code': 'NO_CHECKPOINTS'})
        for path in candidates:
            source = {'root': number, 'relative_path': path.relative_to(root).as_posix()}
            try:
                if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                    errors.append({**source, 'code': 'INVALID_CHECKPOINT_FILE'})
                    continue
                with path.open('rb') as stream:
                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            except (OSError, RuntimeError):
                errors.append({**source, 'code': 'CHECKPOINT_UNREADABLE'})
                continue
            files[path.name].append({**source, 'sha256': digest})
    duplicates = []
    for name, sources in sorted(files.items()):
        if len(sources) > 1:
            matched = len({source['sha256'] for source in sources}) == 1
            duplicates.append({'name': name, 'kind': 'IDENTICAL_BYTES' if matched else 'CONFLICTING_BYTES',
                               'sources': sources})
    return {'check': 'E8_CHECKPOINT_BYTES', 'errors': errors, 'unique_names': len(files),
            'files_hashed': sum(map(len, files.values())), 'duplicates': duplicates}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='check', required=True)
    e6 = commands.add_parser('e6', help='Check one pinned E6 GT file at specified decision tick starts')
    e6.add_argument('--gt', type=Path, required=True)
    e6.add_argument('--gt-sha256', required=True)
    e6.add_argument('--start-tick', nargs='+', type=int, required=True)
    e6.add_argument('--target', required=True)
    e8 = commands.add_parser('e8', help='Hash checkpoints in extracted run directories')
    e8.add_argument('--run', nargs='+', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.check == 'e6':
        if min(args.start_tick) < 0:
            parser.error('--start-tick must be nonnegative')
        report = inspect_e6(args.gt, args.gt_sha256, args.start_tick, args.target)
        flagged = any(window['findings'] for window in report['windows'])
    else:
        report = inspect_e8(args.run)
        flagged = any(item['kind'] == 'CONFLICTING_BYTES' for item in report['duplicates'])
    attention = bool(report['errors']) or flagged
    report['status'] = 'REVIEW_REQUIRED' if attention else 'OK'
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(attention)


if __name__ == '__main__':
    raise SystemExit(main())
