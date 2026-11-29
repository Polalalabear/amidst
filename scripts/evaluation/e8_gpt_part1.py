"""Mac-only exploratory E8 Part 1. By default only write the ApiGuard estimate."""
import argparse
import base64
from collections import Counter
import fcntl
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
from statistics import median
import subprocess
import sys
import time
from types import SimpleNamespace

from amidst.evaluation import e8_requests
from amidst.evaluation.e8_colab_run import load_pack
from amidst.evaluation.e7_colab_runtime import run_fingerprint, save_group_checkpoint
from amidst.live_mode.service_decider import guarded_responses_transport
from e6_arms_run import MODEL, atomic_write_json, cumulative_check, guarded_transport, ledger_total, write_manifest

LEVELS = ('L0', 'L1', 'L2', 'L3', 'L4')
PILOT = ('L4', 'p0')
PILOT_MAX_FORMAT_FAILURE_RATE = 0.10
MAX_USD = 10.0
IMAGE_DETAIL = 'high'
REASONING_EFFORT = 'medium'
L0_OUTPUT_TOKENS = 256
L1_L4_OUTPUT_TOKENS = 1024
PACK_SHA = 'e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be'
REPO = Path(__file__).resolve().parents[2]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def deny_network(*_args, **_kwargs):
    raise AssertionError('DRY_RUN_NETWORK_DISABLED')


class FrozenPack:
    def __init__(self, root):
        self.root = Path(root).resolve()
        raw = (self.root / 'MANIFEST.sha256').read_bytes()
        self.manifest_sha = sha(raw)
        if self.manifest_sha != PACK_SHA:
            raise ValueError('WRONG_E8_PACK_MANIFEST')
        self.files = {name: digest for digest, name in (row.split(maxsplit=1) for row in raw.decode().splitlines())}
        for name in ('PACK_INFO.json', 'requests/e8_part1.jsonl', 'part2/cases.json'):
            self.checked_bytes(name)
        self.groups = {}
        for req in load_pack(self.root)['requests']:
            if req['level'] in LEVELS:
                key = req['level'], req['perm']
                self.groups.setdefault(key, []).append(req)
        expected = {(level, perm) for level in LEVELS for perm in e8_requests.PERMS}
        if self.groups.keys() != expected:
            raise ValueError('UNEXPECTED_E8_GROUPS')
        bases = None
        for key, reqs in self.groups.items():
            ids = {r['base_id'] for r in reqs}
            groups = Counter(r['dataset_group'].lower() for r in reqs)
            if len(ids) != 116 or groups != {'e3': 68, 'e6': 48} or (bases is not None and bases != ids):
                raise ValueError(f'UNEXPECTED_E8_POINTS: {key}')
            if any(r['request_id'] != f"{r['base_id']}|{key[0]}|{key[1]}" for r in reqs):
                raise ValueError(f'UNEXPECTED_E8_REQUEST_ID: {key}')
            bases = ids

    def checked_bytes(self, rel):
        path = self.root / rel
        if rel not in self.files or path.resolve() != path or not path.is_relative_to(self.root):
            raise ValueError(f'PACK_PATH_DENIED: {rel}')
        raw = path.read_bytes()
        if sha(raw) != self.files[rel]:
            raise ValueError(f'PACK_SHA_MISMATCH: {rel}')
        return raw

    def image(self, rel, *, include_bytes):
        path = PurePosixPath(rel)
        if (len(path.parts) < 3 or path.parts[:2] not in {('part1', 'ref'), ('part1', 'frames')}
                or path.suffix.lower() not in {'.jpg', '.jpeg'} or '..' in path.parts):
            raise ValueError(f'IMAGE_PATH_DENIED: {rel}')
        raw = self.checked_bytes(rel)
        if not raw.startswith(b'\xff\xd8\xff'):
            raise ValueError(f'NOT_A_JPEG: {rel}')
        return base64.b64encode(raw).decode('ascii') if include_bytes else ''


def body_of(pack, system, text, images, level, *, include_bytes):
    content = [{'type': 'input_text', 'text': text}]
    for label, rel in images:
        content.extend(({'type': 'input_text', 'text': label},
                        {'type': 'input_image', 'detail': IMAGE_DETAIL,
                         'image_url': 'data:image/jpeg;base64,' + pack.image(rel, include_bytes=include_bytes)}))
    messages = []
    if system is not None:
        messages.append({'role': 'system', 'content': [{'type': 'input_text', 'text': system}]})
    messages.append({'role': 'user', 'content': content})
    output_tokens = L0_OUTPUT_TOKENS if level == 'L0' else L1_L4_OUTPUT_TOKENS
    return {'model': MODEL, 'input': messages, 'max_output_tokens': output_tokens, 'store': False,
            'reasoning': {'effort': REASONING_EFFORT}}


def dry_run(pack, guard_config):
    class EstimateOnly:
        config = guard_config

        def run(self, *_args):
            return SimpleNamespace(allowed=True, value=None)

    transport = guarded_responses_transport(EstimateOnly(), MODEL, 0, env={}, opener=deny_network)
    estimates = {}
    for key, reqs in pack.groups.items():
        amounts, images = {}, 0
        for req in reqs:
            v = e8_requests.render_vlm(req)
            transport(body_of(pack, v['system'], v['text'], v['images'], key[0], include_bytes=False))
            estimate = transport.last_estimate
            if not estimate['price_known'] or estimate['would_exceed']:
                raise ValueError(f'ApiGuard estimate declined: {key}')
            amounts[req['request_id']] = estimate['est_total_usd']
            images += len(v['images'])
        estimates[key] = (amounts, images)
    return estimates


def record_path(output, key, request_id):
    return output / 'attempts' / '_'.join(key) / (sha(request_id.encode()) + '.json')


def load_attempt(path, fingerprint):
    if not path.exists():
        return None
    doc = json.loads(path.read_text())
    if doc['fingerprint'] != fingerprint or doc['state'] != 'COMPLETE':
        raise RuntimeError(f'UNRESOLVED_OR_MISMATCHED_ATTEMPT: {path.name}')
    return doc['record']


def execute_group(pack, key, output, fingerprint, transport, *, pace_seconds=1.05):
    records = []
    last = float('-inf')
    for req in pack.groups[key]:
        path = record_path(output, key, req['request_id'])
        previous = load_attempt(path, fingerprint)
        if previous is not None:
            records.append(previous)
            continue
        doc = {'request_id': req['request_id'], 'fingerprint': fingerprint, 'state': 'PENDING'}
        receipt = {}

        def call(system, text, images, _max_new):
            nonlocal last
            body = body_of(pack, system, text, images, key[0], include_bytes=True)
            doc['request_body_sha256'] = sha(json.dumps(body, sort_keys=True, ensure_ascii=False).encode())
            doc['image_paths'] = [rel for _, rel in images]
            delay = pace_seconds - (time.monotonic() - last)
            if delay > 0:
                time.sleep(delay)
            atomic_write_json(path, doc)
            last = time.monotonic()
            receipt.update(transport(body))
            return receipt['text']

        ans, error = e8_requests.answer_with_vlm(req, call)
        record = e8_requests.make_record(req, MODEL, ans, error, response_id=receipt['response_id'],
                                         response_text=receipt['text'], response_status=receipt['status'],
                                         latency_s=receipt['latency_s'], usage=receipt['usage'])
        atomic_write_json(path, {**doc, 'state': 'COMPLETE', 'record': record})
        records.append(record)
    level, perm = key
    result = {'model': MODEL, 'level': level, 'perm': perm, 'n': len(records), 'records': records,
              'latency_p50_s': median(r['latency_s'] for r in records),
              'format_invalid': sum(r['error'] is not None for r in records)}
    return save_group_checkpoint(output, MODEL, '_'.join(key), result, fingerprint)


def pilot_format_receipt(checkpoint):
    records = json.loads(checkpoint.read_text())['result']['records']
    failures = sum(row['response_status'] != 'completed' or row['error'] == 'FORMAT_INVALID'
                   for row in records)
    rate = failures / len(records)
    return {'format_total': len(records), 'format_failures': failures, 'format_failure_rate': rate,
            'format_max_failure_rate': PILOT_MAX_FORMAT_FAILURE_RATE}


def pilot_projection(actual, estimated, remaining):
    if actual > 2 * estimated or actual + remaining > MAX_USD:
        raise RuntimeError('L4_P0_COST_REVIEW_REQUIRED')
    return round(actual + remaining, 6)


def validate_pilot(checkpoint, output, actual, estimated, remaining):
    receipt = pilot_format_receipt(checkpoint)
    atomic_write_json(output / 'L4_P0_PILOT.json', {
        **receipt, 'estimate_usd': estimated, 'actual_ledger_usd': actual,
        'projected_total_usd': round(actual + remaining, 6),
    })
    if receipt['format_failure_rate'] > PILOT_MAX_FORMAT_FAILURE_RATE:
        raise RuntimeError('L4_P0_FORMAT_REVIEW_REQUIRED')
    pilot_projection(actual, estimated, remaining)


def precheck(output, estimates, baseline, ledger_dirs, fingerprint, *, estimate_only=False):
    summary = []
    for key, (amounts, images) in estimates.items():
        pending = [cost for rid, cost in amounts.items() if load_attempt(record_path(output, key, rid), fingerprint) is None]
        summary.append({'level': key[0], 'perm': key[1], 'requests': len(amounts), 'image_inputs': images,
                        'est_usd': round(sum(amounts.values()), 6), 'pending_est_usd': round(sum(pending), 6)})
    pending_total = round(sum(r['pending_est_usd'] for r in summary), 6)
    return {'model': MODEL, 'groups': summary, 'est_usd': round(sum(r['est_usd'] for r in summary), 6),
            'run_cap_usd': MAX_USD, 'run_cap_exceeded': pending_total > MAX_USD,
            'cumulative': cumulative_check(baseline, ledger_dirs, pending_total, math.inf if estimate_only else MAX_USD)}


def run(args):
    if args.execute and sys.platform != 'darwin':
        raise ValueError('PAID_E8_RUN_REQUIRES_MAC')
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError('TIMEOUT_MUST_BE_POSITIVE')
    output = args.out.resolve()
    if not args.execute and (output / 'attempts').exists():
        raise ValueError('USE_A_NEW_DIRECTORY_FOR_A_DRY_RUN_RECEIPT')
    output.mkdir(parents=True, exist_ok=True)
    with (output / '.run.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pack = FrozenPack(args.pack)
        keys = [PILOT] + [key for key in sorted(pack.groups) if key != PILOT]
        group_ledgers = {key: output / 'ledger' / '_'.join(key) for key in keys}
        ledger_dirs = list(dict.fromkeys([*(path.resolve() for path in args.ledger_dir), *group_ledgers.values()]))
        _, guard = guarded_transport(MAX_USD, output / 'ledger', 0, env={}, opener=deny_network)
        params = {'model': MODEL, 'store': False, 'image_detail': IMAGE_DETAIL,
                  'output_caps': {'L0': L0_OUTPUT_TOKENS, 'L1-L4': L1_L4_OUTPUT_TOKENS},
                  'reasoning_effort': REASONING_EFFORT, 'temperature': 'OMITTED_UNSUPPORTED_WITH_REASONING',
                  'seed': 'OMITTED_NOT_DOCUMENTED_IN_RESPONSES',
                  'timeout_s': args.timeout, 'level_order': [list(key) for key in keys],
                  'pilot_max_format_failure_rate': PILOT_MAX_FORMAT_FAILURE_RATE}
        pins = {name: sha((REPO / name).read_bytes()) for name in ('scripts/evaluation/e8_gpt_part1.py',
                'src/amidst/evaluation/e8_requests.py', 'src/amidst/evaluation/e8_score.py', 'scripts/evaluation/e8_score_run.py')}
        head = subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip()
        fingerprint = run_fingerprint(git_commit=head, dataset_scope='E8_R1_GPT_EXPLORATORY', n_requests=1740,
                                      smoke_mode=False, cpu_sample_cap=None, pinned_deps=[], pack_manifest_sha256=pack.manifest_sha)
        fingerprint.update(parameters=params, source_sha256=pins)
        estimates = dry_run(pack, guard.config)
        try:
            receipt = precheck(output, estimates, args.baseline, ledger_dirs, fingerprint, estimate_only=not args.execute)
            atomic_write_json(output / 'PRECHECK.json', receipt)
            atomic_write_json(output / 'RUN_NOTES.json', {'scope': 'EXPLORATORY_PART1_ONLY', 'parameters': params,
                                                         'source_sha256': pins, 'git_commit': head})
            if not args.execute:
                atomic_write_json(output / 'STATUS.json', {'status': 'DRY_RUN_COMPLETE', 'paid_calls': 0, 'usd_spent': 0})
                print(json.dumps(receipt, ensure_ascii=False, indent=2))
                return
            for key in keys:
                group_receipt = precheck(output, estimates, args.baseline, ledger_dirs, fingerprint)
                pending = next(r['pending_est_usd'] for r in group_receipt['groups'] if (r['level'], r['perm']) == key)
                spent = sum(ledger_total(path) for path in group_ledgers.values())
                if spent + pending > MAX_USD:
                    raise RuntimeError('RUN_COST_REVIEW_REQUIRED')
                other_spend = sum(ledger_total(path) for group, path in group_ledgers.items() if group != key)
                transport, _ = guarded_transport(MAX_USD - other_spend, group_ledgers[key], args.timeout)
                checkpoint = execute_group(pack, key, output, fingerprint, transport)
                if key == PILOT:
                    estimated = sum(estimates[PILOT][0].values())
                    actual = ledger_total(group_ledgers[PILOT])
                    remaining = sum(sum(estimates[k][0].values()) for k in keys if k != PILOT)
                    validate_pilot(checkpoint, output, actual, estimated, remaining)
            atomic_write_json(output / 'STATUS.json', {'status': 'COMPLETE'})
        except (Exception, SystemExit, KeyboardInterrupt) as exc:
            atomic_write_json(output / 'STATUS.json', {'status': 'STOPPED', 'reason': str(exc)})
            raise
        finally:
            write_manifest(output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('pack', 'out', 'baseline'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--ledger-dir', action='append', default=[], type=Path,
                   help='Additional real ApiGuard ledgers after the reconciliation baseline')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true', help='Write estimates only (default)')
    mode.add_argument('--execute', action='store_true', help='Run paid requests only with an authorized budget')
    p.add_argument('--timeout', type=float, default=60)
    run(p.parse_args())


if __name__ == '__main__':
    main()
