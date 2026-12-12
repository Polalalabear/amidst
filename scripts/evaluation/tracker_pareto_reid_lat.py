"""Issue #911. Offline N3-L display sweep and measured local Re-ID delay replay."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager, ExitStack
import json
import math
import platform
from pathlib import Path
import subprocess
from time import perf_counter_ns

import numpy as np

import tracker_n1 as N
import tracker_n3 as N3
import tracker_n3_reid as L
import tracker_n3_tau as TAU
import tracker_n6_appearance as A
import tracker_n6_frames as FR
import tracker_n6_scores as N6

ROOT = N.ROOT
DATA = Path('report/tracker/data')
EVIDENCE = Path('local/evidence')
OUT = DATA / 'pareto-reid-lat'
DOC = Path('docs/evaluation/TRACKER_PARETO_REID_LAT_20261205.md')
TAUS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7)
MAIN = 'N3-L-tau0.5'
PINS = {
    DATA / 'n3-l/arms_report.json': '2f855a8fc9dea8e73ae22134e9fb86d14bb89a14c7d5e86a8e31115762138b13',
    DATA / 'n3-l/entry_b.json': '8a705d56f8dbb523bb393946a453b717d42c9c8bd3c7653a9eee56484d7f89f6',
    DATA / 'tau-sweep/tau_report.json': '44a7155b53147f98105071a5484e44992369caac481387f37bac719d65a9a07a',
    DATA / 'tau-sweep/tau_eval.json': '962ffa8c524fc7ae73a3786219d5add6a0c1bec9558de1ae834660410fe41141',
}
RATE_KEYS = ('follow_rate', 'visible_tracking_coverage', 'conditional_display_precision', 'blind_false_lock_rate')
SAME_COVERAGE_KEYS = ('follow_rate', 'conditional_display_precision', 'blind_false_lock_rate', 'wrong_plus_false_lock_s')
BATCHES = (1, 3)


def pinned_json(path):
    raw = path.read_bytes()
    if N.sha_bytes(raw) != PINS[path]:
        raise SystemExit(f'FROZEN_REPORT_SHA_MISMATCH {path}')
    return json.loads(raw)


def arrival_delay_ticks(latency_ms, dt_s):
    if not math.isfinite(latency_ms) or latency_ms < 0:
        raise ValueError('Latency must be finite and nonnegative')
    return math.ceil(latency_ms / (dt_s * 1000))


class TimedTracker(L.N3LTracker):
    """Schedule the frozen local LRs through the same causal replay queue as cached cloud evidence."""

    def __init__(self, *args, latency_by_batch, **kwargs):
        super().__init__(*args, **kwargs)
        self.latency_by_batch = latency_by_batch
        self.log['local_schedule'] = []
        self.log['local_accepted'] = []

    def _ask(self, tick, obs, asc, had, dets, last_tick):
        now = super()._ask(tick, obs, asc, had, dets, last_tick)
        local = [item for item in now if item.get('temp')]
        if not local:
            return now
        size = len(local)
        latency_ms = self.latency_by_batch[size]
        t_a = tick + arrival_delay_ticks(latency_ms, self.p['dt_s'])
        status = 'QUEUED'
        if t_a > tick + self.n3['window_ticks']:
            status = 'LATE_DROPPED'
        elif t_a > last_tick:
            status = 'ARRIVES_AFTER_END'
        self.log['local_schedule'].append({'t_e': tick, 't_a': t_a, 'size': size, 'status': status})
        if t_a == tick:
            return now
        if status == 'QUEUED':
            self.pending.setdefault(t_a, []).extend(dict(item, t_a=t_a) for item in local)
        return [item for item in now if not item.get('temp')]

    def _accept(self, items, now):
        start = super()._accept(items, now)
        for item in items:
            if item.get('temp'):
                if not item['t_e'] <= item['t_a'] == now <= item['t_e'] + self.n3['window_ticks']:
                    raise RuntimeError('LOCAL_EVIDENCE_ACCEPTED_OUTSIDE_ARRIVAL')
                self.log['local_accepted'].append({'t_e': item['t_e'], 't_a': now})
        return start


def replay(inp, source, reid, tau, latency_by_batch=None):
    """Inference only. The pack loader and this entry point receive no scoring inputs."""
    p = dict(N.PARAMS, tau_show=tau)
    results = {}
    for cid, meta in sorted(inp['cases'].items()):
        b1 = inp['b1'][cid]
        ticks = inp['ticks'][cid]
        args = (cid, meta['cameras'], inp['graph'], N.first_acquire(b1), A.reference_of(b1), source)
        options = dict(p=p, reid=reid, lspec=L.L_ARMS['N3-L'])
        if latency_by_batch is None:
            tracker = L.N3LTracker(*args, **options)
        else:
            tracker = TimedTracker(*args, **options, latency_by_batch=latency_by_batch)
        rows, beliefs = [], []
        for item in ticks:
            row, belief = tracker.step3(item['tick'], item['cands'], item['dets'], ticks[-1]['tick'])
            rows.append(row)
            beliefs.append(belief)
        tracker.log['effective'] = tracker.effective()
        results[cid] = {'rows': rows, 'beliefs': beliefs, 'log': tracker.log}
    return results


def rows_of(result):
    return {cid: doc['rows'] for cid, doc in result.items()}


def verify_frozen_rows(result, report):
    want = report['arms']['N3-L']['cases']
    if set(result) != set(want) or len(want) != 28:
        raise SystemExit('FROZEN_N3_L_CASE_SET_MISMATCH')
    hashes = {}
    for cid, doc in result.items():
        raw = N.dump_bytes({'schema': L.SCHEMA, 'case_id': cid, 'arm': 'N3-L',
                            'identity': 'UNCONFIRMED', 'rows': doc['rows']})
        hashes[cid] = N.sha_bytes(raw)
        if hashes[cid] != want[cid]['sha256'] or len(doc['rows']) != want[cid]['ticks']:
            raise SystemExit(f'FROZEN_N3_L_ROW_SHA_MISMATCH {cid}')
    return hashes


def benchmark_frames(inp, scores, evidence):
    """Three GT-free query-sized crops from the first frozen Vega case, plus its Baseline reference."""
    case_id = 'E3-C1'
    key, _ = FR.frames_source(case_id)
    name, digest = N6.FRAME_MANIFESTS[key]
    root = evidence / FR.ROOTS[key]
    raw = (root / name).read_bytes()
    if N.sha_bytes(raw) != digest:
        raise SystemExit('BENCHMARK_FRAME_MANIFEST_MISMATCH')
    pins = dict((rel.strip().lstrip('*'), sha) for sha, rel in
                (line.split(maxsplit=1) for line in raw.decode().splitlines() if line.strip()))
    ref = A.reference_of(inp['b1'][case_id])
    if ref is None:
        raise SystemExit('BENCHMARK_REFERENCE_MISSING')
    samples, seen = [], set()
    for row in inp['ticks'][case_id]:
        if row['tick'] <= ref['tick'] or row['tick'] % N3.N3_PARAMS['query_stride_ticks']:
            continue
        for cam, dets in sorted(row['dets'].items()):
            for detection in dets:
                box = detection['bbox']
                key = (cam, tuple(box))
                if N3.crop_rows(box) >= N3.N3_PARAMS['min_crop_rows'] and key not in seen:
                    samples.append({'tick': row['tick'], 'camera_id': cam, 'box': box})
                    seen.add(key)
                if len(samples) == 3:
                    break
            if len(samples) == 3:
                break
        if len(samples) == 3:
            break
    if len(samples) != 3:
        raise SystemExit('BENCHMARK_NEEDS_THREE_CANDIDATES')

    def load(item):
        path = FR.frame_path(evidence, case_id, item['tick'], item['camera_id'])
        frame, sha = FR.load_frame(path)
        if pins.get(path.relative_to(root).as_posix()) != sha:
            raise SystemExit(f'BENCHMARK_FRAME_SHA_MISMATCH {item}')
        return (frame, item['box']), {**item, 'path': path.as_posix(), 'sha256': sha,
                                     'bytes': path.stat().st_size}

    ref_input, ref_receipt = load(ref)
    pairs, receipts = zip(*(load(item) for item in samples), strict=True)
    family = inp['cases'][case_id]['family']
    cal = json.loads(scores.read_bytes())['calibration'][family]['reid']
    return ref_input, pairs, cal, {'case': case_id, 'family': family, 'reference': ref_receipt,
                                  'candidates': receipts, 'frame_manifest_sha256': digest}


def hardware():
    fields = {}
    if platform.system() == 'Darwin':
        report = subprocess.check_output(['system_profiler', 'SPHardwareDataType', '-json'], text=True)
        row = json.loads(report)['SPHardwareDataType'][0]
        fields = {key: row.get(key) for key in ('machine_name', 'machine_model', 'chip_type', 'number_processors',
                                               'physical_memory')}
    return {'os': platform.system(), 'macos': platform.mac_ver()[0], 'architecture': platform.machine(), **fields}


@contextmanager
def python_runtime(weights):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    session = ort.InferenceSession(weights, opts, providers=['CPUExecutionProvider'])
    name = session.get_inputs()[0].name
    yield lambda x: session.run(None, {name: x})[0], {'version': ort.__version__, 'binding': 'Python'}


@contextmanager
def native_runtime(weights, library):
    """Bind the CPU-only ORT 1.16.3 C ABI for Macs with a dylib and no Python wheel."""
    import ctypes as c

    ptr, size, string = c.c_void_p, c.c_size_t, c.c_char_p
    lib = c.CDLL(str(library))

    class ApiBase(c.Structure):
        _fields_ = [('api', c.CFUNCTYPE(c.POINTER(ptr), c.c_uint32)),
                    ('version', c.CFUNCTYPE(string))]

    lib.OrtGetApiBase.restype = c.POINTER(ApiBase)
    base = lib.OrtGetApiBase().contents
    version = base.version().decode()
    if version != '1.16.3':
        raise SystemExit(f'EXPECTED_NATIVE_ORT_1.16.3 got {version}')
    api = base.api(16)

    def bind(slot, result, *params):
        return c.CFUNCTYPE(result, *params)(api[slot])

    # OrtApi slot order from the official onnxruntime_c_api.h (ABI v16).
    error_message = bind(2, string, ptr)
    release_status = bind(93, None, ptr)
    create_tensor = bind(49, ptr, ptr, ptr, size, c.POINTER(c.c_int64), size, c.c_int, c.POINTER(ptr))
    release_value = bind(96, None, ptr)
    run = bind(9, ptr, ptr, ptr, c.POINTER(string), c.POINTER(ptr), size,
               c.POINTER(string), size, c.POINTER(ptr))

    def check(status):
        if status:
            try:
                raise RuntimeError(error_message(status).decode())
            finally:
                release_status(status)

    def owned(stack, create, release_slot, *args):
        handle = ptr()
        check(create(*args, c.byref(handle)))
        stack.callback(bind(release_slot, None, ptr), handle)
        return handle

    with ExitStack() as stack:
        env = owned(stack, bind(3, ptr, c.c_int, string, c.POINTER(ptr)), 92, 2, b'osnet-ain')
        opts = owned(stack, bind(10, ptr, c.POINTER(ptr)), 100)
        for slot, value in ((13, 0), (24, 1), (25, 1)):  # sequential, intra=1, inter=1
            check(bind(slot, ptr, ptr, c.c_int)(opts, value))
        session = owned(stack, bind(8, ptr, ptr, ptr, size, ptr, c.POINTER(ptr)), 95,
                        env, c.cast(string(weights), ptr), len(weights), opts)
        memory = owned(stack, bind(69, ptr, c.c_int, c.c_int, c.POINTER(ptr)), 94, 1, 0)
        allocator = ptr()
        check(bind(78, ptr, c.POINTER(ptr))(c.byref(allocator)))

        def name(slot):
            value = ptr()
            check(bind(slot, ptr, ptr, size, ptr, c.POINTER(ptr))(session, 0, allocator, c.byref(value)))
            try:
                return (string * 1)(c.string_at(value))
            finally:
                check(bind(76, ptr, ptr, ptr)(allocator, value))

        input_name, output_name = name(36), name(37)
        tensor_data = bind(51, ptr, ptr, c.POINTER(ptr))

        def infer(batch):
            batch = np.ascontiguousarray(batch)
            dimensions = (c.c_int64 * batch.ndim)(*batch.shape)
            tensor, output, data = ptr(), (ptr * 1)(), ptr()
            check(create_tensor(memory, batch.ctypes.data, batch.nbytes, dimensions, batch.ndim, 1, c.byref(tensor)))
            try:
                check(run(session, None, input_name, (ptr * 1)(tensor), 1, output_name, 1, output))
                check(tensor_data(output[0], c.byref(data)))
                # Only used with the SHA-256 pinned OSNet graph, which outputs float32 [batch, 512].
                return np.ctypeslib.as_array(c.cast(data, c.POINTER(c.c_float)),
                                            shape=(len(batch), 512)).copy()
            finally:
                release_value(output[0])
                release_value(tensor)

        yield infer, {'version': version, 'binding': 'C ABI via ctypes', 'library_sha256': N6.sha_file(library)}


def prepare_batch(pairs):
    return np.stack([A.reid_input(A.crop_of(frame, box)) for frame, box in pairs]).astype(np.float32)


def normalize(embedding):
    vector = np.asarray(embedding, dtype=np.float64)
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm > 0 else None


def latency_stats(samples_ns, size):
    ms = np.asarray(samples_ns) / 1e6
    avg = float(ms.mean())
    p50, p95 = np.percentile(ms, [50, 95])
    return {'p50_ms': float(p50), 'p95_ms': float(p95), 'mean_ms': avg,
            'batches_per_s': 1000 / avg, 'candidates_per_s': size * 1000 / avg}


def benchmark(inp, args):
    from PIL import __version__ as pillow_version

    weights = args.weights.read_bytes()
    if N.sha_bytes(weights) != N6.WEIGHTS_SHA:
        raise SystemExit('OSNET_WEIGHTS_SHA_MISMATCH')
    ref, candidates, calibration, receipt = benchmark_frames(inp, args.reid, args.evidence)
    with (native_runtime(weights, args.ort_library) if args.ort_library else python_runtime(weights)) as (infer, runtime):
        results = measure_stages(infer, ref, candidates, calibration, args)
    return {'schema': 'amidst.tracker-osnet-mac-latency.v1', 'usd': 0, 'gt_read': False,
            'hardware': hardware(), 'runtime': {**runtime, 'provider': 'CPUExecutionProvider', 'threads_intra': 1,
                'threads_inter': 1, 'execution': 'sequential', 'python': platform.python_version(),
                'numpy': np.__version__, 'pillow': pillow_version},
            'weights': {'path': args.weights.as_posix(), 'sha256': N6.WEIGHTS_SHA, 'bytes': len(weights)},
            'inputs': receipt, 'warmup_per_batch': args.warmup, 'runs_per_batch': args.runs,
            'timing': 'perf_counter_ns; decoded RGB resident; session and Baseline reference embedding warm',
            'stages': results}


def measure_stages(infer, ref, candidates, calibration, args):
    ref_embedding = normalize(infer(prepare_batch([ref]))[0])
    if ref_embedding is None:
        raise SystemExit('BENCHMARK_REFERENCE_EMBEDDING_MISSING')

    def calibrate(output):
        return [A.loglr(calibration, A.cosine(normalize(emb), ref_embedding)) for emb in output]

    results = {}
    for size in BATCHES:
        pairs = candidates[:size]
        batch = prepare_batch(pairs)
        embedding = infer(batch)
        if embedding.shape != (size, 512) or not np.isfinite(embedding).all():
            raise SystemExit(f'OSNET_OUTPUT_INVALID batch={size}')
        if size == 1:
            single = embedding[0]
        elif not np.allclose(embedding[0], single, atol=1e-5, rtol=1e-4):
            raise SystemExit('OSNET_BATCH_SINGLE_DISAGREE')
        for _ in range(args.warmup):
            calibrate(infer(prepare_batch(pairs)))

        samples = {stage: [] for stage in ('crop_resize_normalize', 'onnx_inference', 'cosine_calibration', 'end_to_end')}
        for _ in range(args.runs):
            start = perf_counter_ns()
            batch = prepare_batch(pairs)
            prepped = perf_counter_ns()
            output = infer(batch)
            inferred = perf_counter_ns()
            calibrate(output)
            finish = perf_counter_ns()
            samples['crop_resize_normalize'].append(prepped - start)
            samples['onnx_inference'].append(inferred - prepped)
            samples['cosine_calibration'].append(finish - inferred)
            samples['end_to_end'].append(finish - start)
        results[str(size)] = {stage: latency_stats(values, size) for stage, values in samples.items()}
    return results


def latency_policy(bench, percentile):
    one, three = (bench['stages'][str(n)]['end_to_end'][percentile] for n in BATCHES)
    # Use the measured batch-3 duration for size 2 as a conservative proxy.
    return {1: one, 2: three, 3: three}


def display_counts(S, rows, classes, counts, is_shown):
    result = Counter(visible_shown=0, known_shown=0, blind=0)
    for row in rows:
        label = classes[row['tick']]
        visible = label in S.VISIBLE_CLASSES
        blind = label in S.BLIND_CLASSES
        shown = is_shown(row['tracking'])
        result['visible_shown'] += visible and shown
        result['known_shown'] += (visible or blind) and shown
        result['blind'] += blind
    return dict(counts, **result, wrong_camera=sum(v == 'WRONG_CAMERA' for v in classes.values()))


def divide(num, den):
    return num / den if den else None


def metrics(counts, tick_s):
    values = dict(zip(RATE_KEYS, (
        divide(counts['correct'], counts['visible']),
        divide(counts['visible_shown'], counts['visible']),
        divide(counts['correct'], counts['known_shown']),
        divide(counts['false_lock'], counts['blind']),
    ), strict=True))
    values.update({f'{key}_s': round(counts[key] * tick_s, 9)
                   for key in ('wrong', 'wrong_camera', 'false_lock', 'same_color', 'lost')})
    values['wrong_plus_false_lock_s'] = round((counts['wrong'] + counts['false_lock']) * tick_s, 9)
    return values


def paired_metrics(arm, base, tick_s):
    a, b = metrics(arm, tick_s), metrics(base, tick_s)
    result = {k: (a[k] - b[k] if a[k] is not None and b[k] is not None else None) for k in a}
    result['C1_wrong_minus_80pct_b1_s'] = a['wrong_s'] - 0.8 * b['wrong_s'] if b['wrong_s'] > 0 else None
    result['C3_follow_minus_b1_plus_2pt'] = None if result['follow_rate'] is None else result['follow_rate'] + 0.02
    return result


def summarize_intervals(point, samples, include_keys=None):
    out = {}
    keys = point if include_keys is None else include_keys
    for key in keys:
        values = sorted(d[key] for d in samples if d[key] is not None)
        low = int(((1 - 0.95) / 2) * len(values))
        high = min(len(values) - 1, int(((1 + 0.95) / 2) * len(values)))
        out[key] = {'point': point[key], 'ci95_family_bootstrap': [values[low], values[high]] if values else None}
    return out


def bootstrap_groups(per_case, family_of, draws):
    families = {}
    total = Counter()
    for cid, row in per_case.items():
        families.setdefault(family_of[cid], Counter()).update(row)
        total.update(row)
    keys = list(total)
    matrix = np.array([[families[f][k] for k in keys] for f in sorted(families)], dtype=np.int64)
    counts = matrix[draws].sum(axis=1).tolist()
    return dict(total), [dict(zip(keys, row, strict=True)) for row in counts]


def pareto_names(points, coverage_key):
    """Observed nondominated points maximizing y and minimizing combined errors."""
    valid = {name: (p['metrics'][coverage_key]['point'], p['metrics']['wrong_plus_false_lock_s']['point'])
             for name, p in points.items() if p['metrics'][coverage_key]['point'] is not None}
    return [name for name, (y, x) in sorted(valid.items(), key=lambda item: (item[1][1], -item[1][0], item[0]))
            if not any(y2 >= y and x2 <= x and (y2 > y or x2 < x) for y2, x2 in valid.values())]


def observed_point(arm):
    return {k: v['point'] for k, v in arm['metrics'].items()}


def coverage_at(points, coverage):
    """Get observed or linearly interpolated metrics within a curve's sampled coverage."""
    ordered = sorted(points.items(), key=lambda pair: pair[1]['visible_tracking_coverage'])
    for name, p in ordered:
        if p['visible_tracking_coverage'] == coverage:
            return {'mode': 'observed', 'arms': [name], 'metrics': {k: p[k] for k in SAME_COVERAGE_KEYS}}
    for (lo_name, lo), (hi_name, hi) in zip(ordered, ordered[1:]):
        low, high = lo['visible_tracking_coverage'], hi['visible_tracking_coverage']
        if low < coverage < high:
            weight = (coverage - low) / (high - low)
            return {'mode': 'linear_interpolation', 'arms': [lo_name, hi_name], 'weight_upper': weight,
                    'metrics': {k: lo[k] + weight * (hi[k] - lo[k]) for k in SAME_COVERAGE_KEYS}}
    return {'mode': 'outside_sampled_range'}


def match_coverages(points):
    curves = {model: {name: observed_point(p) for name, p in points.items()
                     if name == model or name.startswith(f'{model}-tau')}
              for model in ('B1', 'N1', 'N3', 'N3-L')}
    anchors = {**curves['B1'], **curves['N3-L']}
    return {name: {'coverage': p['visible_tracking_coverage'], 'comparisons': {
                model: coverage_at(curve, p['visible_tracking_coverage']) for model, curve in curves.items()}}
            for name, p in anchors.items()}


def score_experiment(args, rows_by_arm, expected):
    # GT enters only here. The frozen N3 evaluator's oracle replay is deliberately not invoked.
    import random
    import tracker_n1_eval as N1E
    import tracker_n3_tau_eval as TauEval
    import tracker_n6_eval as N6E
    import tracker_stage0 as T

    S, inp, _, regimes, b1_scored, gates, gt_source = TauEval.gates_and_inputs(args)
    if inp['gt_list_sha256'] != expected['inputs']['gt_list_sha256']:
        raise SystemExit('SCORING_GT_DIFFERS_FROM_FROZEN')
    families = {cid: meta['family'] for cid, meta in inp['cases'].items()}
    n_families = len(set(families.values()))
    if len(families) != 28 or n_families != 16:
        raise SystemExit('EXPECTED_28_SEGMENTS_AND_16_FAMILIES')
    rng = random.Random(S.BOOT_SEED)
    draws = np.array([[rng.randrange(n_families) for _ in range(n_families)] for _ in range(S.BOOT_N)])
    tick_s = S.TICK_US / 1e6
    expected_ticks = expected['main']['N3-L']['ticks']
    arms, boot = {}, {}
    for name, rows in rows_by_arm.items():
        scored = b1_scored if name == 'B1' else T.score_group(S, inp, rows, regimes)
        errors = N6E.error_counts(S, inp, rows, scored['classes'])
        if name == MAIN and (errors['total'] != expected_ticks or
                             errors['per_case'] != expected['main']['N3-L']['per_case_ticks'] or
                             scored['totals'] != expected['main']['N3-L']['totals']):
            raise SystemExit('FROZEN_N3_L_SCORES_DIFFER')
        per_case = {cid: display_counts(S, rows[cid], scored['classes'][cid], errors['per_case'][cid], T.is_shown)
                    for cid in rows}
        total, resamples = bootstrap_groups(per_case, families, draws)
        if total['visible'] + total['blind'] + scored['totals']['gt_unknown_ticks'] != sum(map(len, rows.values())):
            raise SystemExit(f'UNCLASSIFIED_SCORING_TICKS {name}')
        if name == 'B1':
            base, base_resamples = total, resamples
        arm_metrics = metrics(total, tick_s)
        arms[name] = {'ticks': total, 'frozen_scorer_totals': scored['totals'], 'per_case_ticks': per_case,
                      'metrics': summarize_intervals(arm_metrics, [metrics(d, tick_s) for d in resamples]),
                      'verdict_vs_b1': None if name == 'B1' else N1E.verdict(total, base),
                      'deltas_vs_b1': summarize_intervals(paired_metrics(total, base, tick_s),
                          [paired_metrics(a, b, tick_s) for a, b in zip(resamples, base_resamples, strict=True)])}
        boot[name] = resamples
    effects = {}
    for name in rows_by_arm:
        if not name.startswith('N3-L-mac-'):
            continue
        point = paired_metrics(arms[name]['ticks'], arms[MAIN]['ticks'], tick_s)
        resamples = [paired_metrics(a, b, tick_s) for a, b in zip(boot[name], boot[MAIN], strict=True)]
        effects[name] = summarize_intervals(point, resamples, (*RATE_KEYS, 'wrong_s', 'wrong_camera_s', 'false_lock_s',
                                                             'same_color_s', 'lost_s', 'wrong_plus_false_lock_s'))
    meta = {'gates': gates, 'gt_source': gt_source, 'gt_list_sha256': inp['gt_list_sha256'],
            'scorer_sha256': T.F4.SCORER_SHA, 'mac_index_sha256': T.MAC_INDEX_SHA,
            'segments': len(families), 'families': n_families, 'ticks': sum(map(len, rows_by_arm['B1'].values())),
            'bootstrap': {'n': S.BOOT_N, 'seed': S.BOOT_SEED, 'level': 0.95, 'unit': 'family', 'paired': True}}
    return arms, effects, meta


def figure(points, out):
    import matplotlib

    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    from matplotlib.ticker import PercentFormatter

    style = {'B1': ('#262626', 'D', ''), 'N1': ('#737d87', '^', '--'),
             'N3': ('#ce7731', 's', '--'), 'N3-L': ('#126681', 'o', '-')}
    panels = (
        ('wrong_plus_false_lock_s', 'follow_rate', 'Correct-follow rate'),
        ('wrong_plus_false_lock_s', 'visible_tracking_coverage', 'Visible tracking coverage'),
        ('visible_tracking_coverage', 'conditional_display_precision', 'Precision when displayed'),
    )
    with plt.rc_context({'svg.hashsalt': 'issue-911', 'font.size': 10, 'axes.spines.top': False,
                        'axes.spines.right': False, 'savefig.facecolor': 'white'}):
        fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.4), layout='constrained')
        for ax, (xkey, ykey, ylabel) in zip(axes, panels, strict=True):
            for model, (color, marker, line) in style.items():
                series = [(n, p['metrics']) for n, p in points.items()
                          if n == model or n.startswith(f'{model}-tau')]
                xs = [p[xkey]['point'] for _, p in series]
                ys = [p[ykey]['point'] for _, p in series]
                ax.plot(xs, ys, label='Baseline' if model == 'B1' else model, color=color, marker=marker, ls=line,
                        lw=1.7, ms=5, zorder=4 if model == 'N3-L' else 3)
                if model in ('B1', 'N3-L'):
                    bounds = np.asarray([p[ykey]['ci95_family_bootstrap'] for _, p in series]).T
                    low, high = bounds
                    ax.vlines(xs, low, high, color=color, alpha=0.22, lw=1, zorder=2)
                if model == 'N3-L':
                    for i, (name, _) in enumerate(series):
                        if xkey == 'visible_tracking_coverage':
                            dx, dy = (4, 6) if i % 2 else (-4, -14)
                        else:
                            dx, dy = (-4, 6) if i % 2 else (4, -14)
                        ax.annotate(name.rsplit('tau', 1)[1], (xs[i], ys[i]), xytext=(dx, dy),
                                    textcoords='offset points', ha='right' if dx < 0 else 'left',
                                    color=color, fontsize=8)
            ax.set_ylabel(ylabel)
            ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            if xkey == 'visible_tracking_coverage':
                ax.set_xlabel('Visible tracking coverage')
                ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            else:
                ax.set_xlabel('Wrong person/camera + blind false-lock time (s)')
            ax.grid(axis='y', color='#dbe1e6', lw=0.7)
        axes[0].legend(loc='upper left', ncols=2, frameon=False)
        fig.suptitle('N3-L display threshold Pareto frontier', x=0.01, ha='left', fontsize=15, fontweight='bold')
        stem = out / 'fig_pareto_n3l'
        svg = stem.with_suffix('.svg')
        fig.savefig(svg, metadata={'Date': None})
        svg.write_text('\n'.join(line.rstrip() for line in svg.read_text().splitlines()) + '\n')
        fig.savefig(stem.with_suffix('.png'), dpi=300)
        plt.close(fig)


def schedule_audit(result):
    scheduled, accepted = Counter(), Counter()
    for cid, doc in result.items():
        log = doc['log']
        wanted = Counter()
        for item in log['local_schedule']:
            if item['status'] == 'QUEUED':
                wanted[item['t_e'], item['t_a']] += item['size']
            scheduled[item['status']] += item['size']
        got = Counter((item['t_e'], item['t_a']) for item in log['local_accepted'])
        if wanted != got:
            raise SystemExit(f'LOCAL_ARRIVAL_COUNT_MISMATCH {cid}')
        for (t_e, t_a), count in got.items():
            accepted[t_a - t_e] += count
    return {'scheduled_by_status': dict(scheduled), 'accepted_by_delay_ticks': dict(accepted)}


def validate_inference(inp, result):
    failures = N3.format_gates(inp, result)
    failures['A14_failures'] = L.check_a14(result, stack=False)
    if any(failures.values()):
        raise SystemExit(f'REPLAY_GATES_FAILED {failures}')


def run_inference(inp, source, reid, frozen, bench):
    sweep = {}
    for tau in (0.5, *(t for t in TAUS if t != 0.5)):
        print(f'Replaying N3-L tau={tau:.1f}', flush=True)
        res = replay(inp, source, reid, tau)
        validate_inference(inp, res)
        if tau == 0.5:
            frozen_rows = verify_frozen_rows(res, frozen)
        sweep[tau] = res
    g2 = TAU.gate_g2(sweep)
    if not g2['passed']:
        raise SystemExit(f'TAU_CHANGED_BELIEFS_OR_QUERIES {g2}')
    results = {TAU.arm_name('N3-L', tau): res for tau, res in sorted(sweep.items())}
    policies, schedules = {}, {}
    for percentile in ('p50_ms', 'p95_ms'):
        name = 'N3-L-mac-' + percentile.split('_')[0]
        latency = latency_policy(bench, percentile)
        delay = {n: arrival_delay_ticks(ms, N.PARAMS['dt_s']) for n, ms in latency.items()}
        duplicate = next((arm for arm, policy in policies.items() if policy['delay_ticks'] == delay), None)
        policies[name] = {'latency_ms': latency, 'delay_ticks': delay, 'identical_schedule_to': duplicate}
        if duplicate:
            results[name], schedules[name] = results[duplicate], schedules[duplicate]
        else:
            print(f'Replaying {name}, delay in ticks by batch size {delay}', flush=True)
            result = replay(inp, source, reid, 0.5, latency)
            validate_inference(inp, result)
            schedules[name] = schedule_audit(result)
            results[name] = result
    return results, {'frozen_row_sha256_by_case': frozen_rows, 'tau_log_and_belief_gate': g2,
                     'row_sha256': {name: TAU.all_rows_sha(res) for name, res in results.items()},
                     'local_schedules': schedules, 'mac_latency_policies': policies}


def manifest(out, bench, summary):
    generated = ('summary.json', 'tau_sweep.json', 'latency_bench.json', 'fig_pareto_n3l.svg', 'fig_pareto_n3l.png')
    lines = ['# #911 實驗 B／C 產物清單', '', '探索性評估，28 段、16 家族，支出 USD 0。', '',
             '| 檔案 | 位元組 | SHA-256 |', '| --- | ---: | --- |']
    for name in generated:
        path = out / name
        lines.append(f'| `{name}` | {path.stat().st_size} | `{N6.sha_file(path)}` |')
    lines.extend(['', '圖與掃描可由凍結輸入重產。重新量測的 wall-clock 時間會浮動。', '',
                  '## 輸入', '', '| 檔案或來源 | SHA-256 |', '| --- | --- |'])
    for path, sha in summary['inputs'].items():
        lines.append(f'| `{path}` | `{sha}` |')
    native_sha = bench['runtime'].get('library_sha256')
    if native_sha:
        lines.append(f'| 本機 ONNX Runtime C ABI 動態庫 | `{native_sha}` |')
    lines.extend(['', '影格裁切座標、單檔大小與 SHA-256 見 `latency_bench.json`。凍結 N1／N3 逐段列的 SHA-256 見'
                  ' `../tau-sweep/tau_report.json`。GT 檔案保留於 LOCAL，評分讀取的清單以整體 SHA-256 綁定。'])
    (out / 'MANIFEST.md').write_text('\n'.join(lines) + '\n')


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--evidence', type=Path, default=EVIDENCE)
    ap.add_argument('--pack', type=Path, default=EVIDENCE / 'e8-pack-20261128/pack')
    ap.add_argument('--n5-run', type=Path, default=EVIDENCE / 'tracker-n5-cloud-20261201/r1')
    ap.add_argument('--reid', type=Path, default=EVIDENCE / 'tracker-n6-20261130/scores.json')
    ap.add_argument('--tau-arms', type=Path, default=EVIDENCE / 'tracker-n3-tau-20261201/arms')
    ap.add_argument('--mac-index', type=Path, default=EVIDENCE / 'e8-pack-20261128/mac_index.json')
    ap.add_argument('--gt-dir', type=Path, action='append')
    ap.add_argument('--f4-report', type=Path, default=EVIDENCE / 'f4-658-20261122/report.json')
    ap.add_argument('--weights', type=Path, default=Path('local/data/reid-osnet-ain-20261130') / N6.WEIGHTS['file'])
    ap.add_argument('--ort-library', type=Path, help='optional existing ORT 1.16.3 dylib when the Python wheel is unavailable')
    ap.add_argument('--runs', type=int, default=240)
    ap.add_argument('--warmup', type=int, default=25)
    ap.add_argument('--out', type=Path, default=OUT)
    ap.add_argument('--doc', type=Path, default=DOC)
    args = ap.parse_args(argv)
    if args.runs < 200 or args.warmup < 1:
        ap.error('benchmark requires at least 200 measured runs and a positive warm-up')
    args.gt_dir = args.gt_dir or [args.evidence / 'e3-gt-rebuilt-20261130', args.evidence / 'e6-formal-20261127']
    args.allow_rebuilt_gt = True  # gates_and_inputs checks the exact approved list hash and F4 scores.
    return args


def main(argv=None):
    args = parse_args(argv)
    pack = N.Pack(args.pack)
    inp = N.load(pack)
    source = N3.CacheSource(args.n5_run)
    reid = L.ReidScores(args.reid)
    frozen = pinned_json(DATA / 'n3-l/arms_report.json')
    if frozen['gt_read'] or frozen['source_sha256'] != source.sha256 or frozen['reid_sha256'] != reid.sha256:
        raise SystemExit('N3_L_INFERENCE_PROVENANCE_MISMATCH')
    print('Measuring warm CPU OSNet-AIN', flush=True)
    bench = benchmark(inp, args)
    results, replay_meta = run_inference(inp, source, reid, frozen, bench)
    tau_report = pinned_json(DATA / 'tau-sweep/tau_report.json')
    if tau_report['gt_read'] or not tau_report['passed'] or tau_report['source_sha256'] != source.sha256:
        raise SystemExit('REFERENCE_TAU_REPORT_NOT_FROM_FROZEN_INFERENCE')
    rows = {'B1': inp['b1'], **{name: rows_of(run) for name, run in results.items()}}
    for name, cases in sorted(tau_report['arms'].items()):
        if set(cases) != set(inp['cases']):
            raise SystemExit(f'REFERENCE_CASE_MISMATCH {name}')
        rows[name] = {}
        for cid, item in cases.items():
            raw = (args.tau_arms / name / f'{cid}.rows.json').read_bytes()
            if N.sha_bytes(raw) != item['sha256']:
                raise SystemExit(f'REFERENCE_ROW_SHA_MISMATCH {name} {cid}')
            rows[name][cid] = json.loads(raw)['rows']

    print('Scoring completed inference rows against the frozen GT set', flush=True)
    expected = pinned_json(DATA / 'n3-l/entry_b.json')
    arms, effects, score_meta = score_experiment(args, rows, expected)
    tau_eval = pinned_json(DATA / 'tau-sweep/tau_eval.json')
    if score_meta['gt_list_sha256'] != tau_eval['inputs']['gt_list_sha256']:
        raise SystemExit('REFERENCE_GT_LIST_MISMATCH')
    references = {'B1': tau_eval['b1'], **tau_eval['curve_description_only']}
    if any(arms[k]['frozen_scorer_totals'] != r['totals'] for k, r in references.items()):
        raise SystemExit('FROZEN_B1_N1_N3_REFERENCE_TOTALS_DIFFER')
    points = {name: value for name, value in arms.items() if name not in effects}
    sweep = {'schema': 'amidst.tracker-pareto-sweep.v1', 'identity': 'UNCONFIRMED', 'exploratory': True,
             'taus': TAUS, 'scoring': score_meta, 'points': points, 'same_coverage': match_coverages(points),
             'frontiers': {key: {'all_models': pareto_names(points, key),
                                 'N3-L': pareto_names({n: p for n, p in points.items() if n.startswith('N3-L-')}, key)}
                           for key in ('follow_rate', 'visible_tracking_coverage')}}
    inputs = {str(path): digest for path, digest in PINS.items()}
    inputs.update({str(args.n5_run / name): digest for name, digest in source.sha256.items()})
    inputs.update({str(args.pack / 'MANIFEST.sha256'): N.PACK_MANIFEST_SHA, str(args.reid): reid.sha256,
                   str(args.weights): N6.WEIGHTS_SHA, str(args.mac_index): score_meta['mac_index_sha256'],
                   str(args.f4_report): N6.sha_file(args.f4_report),
                   str(N.B1_GRAPH.relative_to(ROOT)): N6.sha_file(N.B1_GRAPH),
                   'approved_gt_file_list': score_meta['gt_list_sha256'],
                   'src/amidst/evaluation/e3_scoring.py': score_meta['scorer_sha256']})
    code = set(L.CODE_FILES + N6.CODE_FILES + TAU.CODE_FILES)
    code.update((str(Path(__file__).resolve().relative_to(ROOT)), 'scripts/evaluation/tracker_n1_eval.py',
                 'scripts/evaluation/tracker_n3_tau_eval.py', 'scripts/evaluation/tracker_n6_eval.py',
                 'scripts/evaluation/tracker_stage0.py', 'scripts/evaluation/e3_f4_score.py'))
    summary = {'schema': 'amidst.tracker-pareto-reid-lat.v1', 'identity': 'UNCONFIRMED',
               'exploratory': True, 'usd': 0, 'gt_read_stage': 'scoring_only', 'inputs': inputs, 'scoring': score_meta,
               'code_sha256': {p: N6.sha_file(ROOT / p) for p in sorted(code)}, 'replay': replay_meta,
               'frozen_tau_0.5': {'exact_case_rows': 28, 'exact_scores': True, 'ticks': arms[MAIN]['ticks'],
                                  'follow_rate_4dp': arms[MAIN]['frozen_scorer_totals']['follow_rate']},
               'latency_replay': {name: {'scored': arms[name], 'delta_vs_0ms': delta} for name, delta in effects.items()}}
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in (('summary.json', summary), ('tau_sweep.json', sweep), ('latency_bench.json', bench)):
        N6.dump(args.out / name, data)
    figure(points, args.out)
    manifest(args.out, bench, summary)
    write_report(args.doc, args.out, bench, summary, sweep)
    print(f'Wrote {args.out} and {args.doc}', flush=True)
    return 0


def write_report(path, out, bench, summary, sweep):
    def pt(arm, metric):
        return arm['metrics'][metric]['point']

    points = sweep['points']
    b1, baseline = points['B1'], points[MAIN]
    n3l = {n: p for n, p in points.items() if n.startswith('N3-L-tau')}
    best_name, best = max(n3l.items(), key=lambda pair: pt(pair[1], 'follow_rate'))
    threshold = b1['metrics']['follow_rate']['point'] - 0.02
    c3 = '達到' if pt(best, 'follow_rate') >= threshold else '低於'
    p50, p95 = (summary['latency_replay'][f'N3-L-mac-{p}'] for p in ('p50', 'p95'))
    mac = p50['scored']
    follow_delta = p50['delta_vs_0ms']['follow_rate']['point'] * 100
    error_delta = p50['delta_vs_0ms']['wrong_plus_false_lock_s']['point']
    lost_delta = p50['delta_vs_0ms']['lost_s']['point']
    match_b1 = sweep['same_coverage']['B1']['comparisons']['N3-L'].get('metrics')
    if match_b1 is not None:
        matched = (f'N3-L 在 Baseline 的 {pt(b1, "visible_tracking_coverage"):.2%} 覆蓋率插值得到 '
                   f'{match_b1["conditional_display_precision"]:.2%} 顯示正確率與 '
                   f'{match_b1["blind_false_lock_rate"]:.2%} 盲區誤鎖率，'
                   f'Baseline 對應為 {pt(b1, "conditional_display_precision"):.2%} 與 '
                   f'{pt(b1, "blind_false_lock_rate"):.2%}。')
    else:
        matched = f'Baseline 的 {pt(b1, "visible_tracking_coverage"):.2%} 覆蓋率超出 N3-L 掃描的觀測範圍。'
    med1, med3 = (bench['stages'][str(i)]['end_to_end'] for i in BATCHES)
    hw = bench['hardware']
    conclusions = [
        f'τ＝0.5 在 28 段逐段重現凍結 SHA-256 與逐段評分，跟對率為 '
        f'{baseline["frozen_scorer_totals"]["follow_rate"]:.2%}（{baseline["ticks"]["correct"]}／{baseline["ticks"]["visible"]} tick）。',
        f'掃描中 {best_name} 的跟對率最高，為 {pt(best, "follow_rate"):.2%}，{c3} Baseline C3 的 {threshold:.2%} 門檻，'
        f'錯人／錯鏡加盲區誤鎖為 {pt(best, "wrong_plus_false_lock_s"):.1f} 秒。',
        matched,
        f'Mac 實測 OSNet-AIN 單候選完整管線 p50／p95 為 {med1["p50_ms"]:.3f}／{med1["p95_ms"]:.3f} ms，'
        f'三候選批次為 {med3["p50_ms"]:.3f}／{med3["p95_ms"]:.3f} ms。',
        f'以 p50 延遲重播 τ＝0.5 時，跟對率為 {pt(mac, "follow_rate"):.2%}（{follow_delta:+.2f} 百分點），'
        f'合計錯誤為 {pt(mac, "wrong_plus_false_lock_s"):.1f} 秒（{error_delta:+.1f} 秒），'
        f'失聯增加 {lost_delta:.1f} 秒，這組重用 28 段的結果屬探索性。'
    ]
    lines = ['# N3-L 同覆蓋率比較與 Mac Re-ID 實測延遲重播', '', *conclusions, '',
             '## 執行前固定的分析規格', '',
             '實驗 B 固定掃描 τ＝0.1 至 0.7，步長 0.1，沿用 N3-L 的 N5 快取、N6 留一家族校準分數、'
             '1 Hz 查詢節奏及 5 Hz 追蹤時鐘。驗證 τ＝0.5 每段輸出列的凍結 SHA-256，並檢查掃描中的'
             ' belief 與查詢記錄逐位元一致。Baseline 取凍結規則輸出，N1 與 N3 使用既有 0.2 至 0.9 掃描列，'
             '逐檔驗證凍結 SHA-256，所有輸出用同一組 GT 複評。', '',
             '實驗 C 用 CPU 單執行緒量測已有 RGB 的三個固定裁切與預先算好的 Baseline 參考 embedding，'
             '分別以一個候選與三個候選做暖機和重複量測。用完整管線 p50 作主重播，p95 作延遲敏感度，'
             '兩個候選採三候選的實測值。以完成後第一個 5 Hz tick 接收證據，'
             '延遲 tick 數為 ceil(ms／200)，維持原證據 tick 並回溯更新 belief。'
             '當同一鍵的雲端快取答案已到，原雲端取代規則仍適用。', '',
             '這批 28 段、16 家族共 7,058 ticks，用於 N 系列前期分析。'
             '所有門檻、Pareto 點及同覆蓋率的插值均為描述性比較，新場景泛化與正式驗收仍待獨立驗證。'
             '評分使用審核過的 16 段 E3 重建 GT 與 12 段 E6 原始 GT。'
             '掃描、量測及重播的推論只使用凍結偵測、像素及推論端快取，GT 只供評分，'
             '身份維持 UNCONFIRMED，支出 USD 0。', '',
             '## 實驗 B', '',
             '可見追蹤覆蓋率＝可評分的可見 tick 中有顯示的比例。顯示正確率＝正確 tick 除以所有'
             '可評分的顯示 tick，包含盲區顯示。盲區誤鎖率＝FALSE_LOCK 除以盲區 tick。'
             'GT_UNKNOWN 排除於這三個比例，本次各組為 0。跟對率＝正確 tick 除以可評分的可見 tick。'
             '圖的垂直線是 Baseline 和 N3-L 的 95% 家族 bootstrap 區間，每次重抽 16 家族，'
             '共 2,000 次，seed 660。完整區間、配對差與 C1–C5 分項保存在 JSON。', '',
             '| 組別 | 跟對率（95% CI） | 覆蓋率 | 顯示正確率 | 盲區誤鎖率 | '
             '錯人／錯鏡 s | 盲區誤鎖 s | 合計 s | 通過的 C |', '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |']
    table = {'Baseline': b1, 'N1-tau0.5': points['N1-tau0.5'], 'N3-tau0.5': points['N3-tau0.5'], **n3l}
    for name, row in table.items():
        lo, hi = row['metrics']['follow_rate']['ci95_family_bootstrap']
        gates = row['verdict_vs_b1'] or {}
        passed = '、'.join(k[:2] for k, v in gates.items() if k.startswith('C') and v) or '—'
        lines.append(f'| {name} | {pt(row, "follow_rate"):.2%}（{lo:.2%} 至 {hi:.2%}） | '
                     f'{pt(row, "visible_tracking_coverage"):.2%} | {pt(row, "conditional_display_precision"):.2%} | '
                     f'{pt(row, "blind_false_lock_rate"):.2%} | {pt(row, "wrong_s"):.1f} | '
                     f'{pt(row, "false_lock_s"):.1f} | {pt(row, "wrong_plus_false_lock_s"):.1f} | {passed} |')
    lines.extend(['', 'C1 比較錯人／錯鏡與 Baseline 的 80%，C2 要求同色混淆少於 Baseline，C3 容許跟對率最多低 2 百分點，'
                  'C4 限制盲區誤鎖，C5 限制錯人／錯鏡加盲區誤鎖。C4 與 C5 都以 Baseline 為上限，'
                  '通過欄為點估計的機械判定。', '',
                  '同覆蓋率以 Baseline 及七個 N3-L 觀測點作錨，包括可用的 N1、N3 鄰點線性插值。'
                  '插值表示比較座標，中間門檻的實際表現仍待量測。表中每格依序為顯示正確率、盲區誤鎖率及合計錯誤秒。'
                  '「—」表示該組的實測覆蓋率範圍未包含該錨。', '',
                  '| 覆蓋率錨 | 覆蓋率 | Baseline | N1 | N3 | N3-L |', '| --- | ---: | --- | --- | --- | --- |'])
    for name, match in sweep['same_coverage'].items():
        cells = []
        for compare in match['comparisons'].values():
            p = compare.get('metrics')
            cells.append('—' if p is None else f'{p["conditional_display_precision"]:.2%}／'
                         f'{p["blind_false_lock_rate"]:.2%}／{p["wrong_plus_false_lock_s"]:.1f} s')
        label = "Baseline" if name == "B1" else name
        lines.append(f'| {label} | {match["coverage"]:.2%} | ' + ' | '.join(cells) + ' |')
    lines.extend(['', '圖與全組觀測 Pareto 前緣見資料包，前緣分別以跟對率或可見追蹤覆蓋率為最大化目標，'
                  '合計錯誤秒為最小化目標。', '',
                  '## 實驗 C', '',
                  f'{hw["machine_name"]}（{hw["machine_model"]}），{hw["chip_type"]}，8 核 CPU（4 效能＋4 效率），'
                  f'{hw["physical_memory"]} RAM，macOS {hw["macos"]}（{hw["architecture"]}）。'
                  f'Python {bench["runtime"]["python"]}，ONNX Runtime {bench["runtime"]["version"]}'
                  f'（{bench["runtime"]["binding"]}，CPUExecutionProvider，循序、intra／inter 各 1 thread）。'
                  f'每種批次暖機 {bench["warmup_per_batch"]} 次、計時 {bench["runs_per_batch"]} 次。'
                  '計時涵蓋在記憶體中的 RGB 裁切、128×256 雙線性縮放、正規化、ONNX 執行、'
                  'embedding L2 正規化、cosine 與凍結校準，排除解碼、磁碟 I/O、模型載入、偵測、'
                  '首次參考 embedding 和 tracker replay 耗時。吞吐量以平均延遲計算。', '',
                  '| 批次 | 階段 | p50 ms | p95 ms | 平均 ms | 批次／s | 候選／s |',
                  '| ---: | --- | ---: | ---: | ---: | ---: | ---: |'])
    labels = {'crop_resize_normalize': '裁切、縮放與正規化', 'onnx_inference': 'ONNX 推論',
              'cosine_calibration': 'cosine 與校準', 'end_to_end': '完整管線'}
    for size, stages in bench['stages'].items():
        for name, row in stages.items():
            lines.append(f'| {size} | {labels[name]} | {row["p50_ms"]:.3f} | {row["p95_ms"]:.3f} | '
                         f'{row["mean_ms"]:.3f} | {row["batches_per_s"]:.2f} | {row["candidates_per_s"]:.2f} |')
    lines.extend(['', '| τ＝0.5 重播 | 跟對率 | 錯人／錯鏡 s | 盲區誤鎖 s | 合計 s | 失聯 s |',
                  '| --- | ---: | ---: | ---: | ---: | ---: |'])
    for name, row in (('0 ms', baseline), ('Mac p50', mac), ('Mac p95', p95['scored'])):
        lines.append(f'| {name} | {pt(row, "follow_rate"):.2%} | {pt(row, "wrong_s"):.1f} | '
                     f'{pt(row, "false_lock_s"):.1f} | {pt(row, "wrong_plus_false_lock_s"):.1f} | {pt(row, "lost_s"):.1f} |')
    dlo, dhi = p50['delta_vs_0ms']['follow_rate']['ci95_family_bootstrap']
    elo, ehi = p50['delta_vs_0ms']['wrong_plus_false_lock_s']['ci95_family_bootstrap']
    same_delay = summary['replay']['mac_latency_policies']['N3-L-mac-p95']['identical_schedule_to']
    schedule_note = ('p50 與 p95 映射到相同到達 tick，因此共用決定性的重播輸出。' if same_delay else
                     'p50 與 p95 的到達 tick 各自依批次大小計算。')
    lines.extend(['', f'p50 相對 0 ms 的跟對率配對差為 {follow_delta:+.2f} 百分點'
                  f'（95% CI {100*dlo:+.2f} 至 {100*dhi:+.2f}），合計錯誤為 {error_delta:+.1f} 秒'
                  f'（95% CI {elo:+.1f} 至 {ehi:+.1f}）。{schedule_note}'
                  '結果反映 5 Hz 時鐘的離散化與凍結候選快取條件。'
                  '新提問若缺雲端快取，沿用既有 NOT_CACHED 行為；本次未送出 API 請求。', '',
                  '## 重現與 SHA-256', '',
                  '使用本機指定的 Amidst Python 執行。已有 Python `onnxruntime` 套件時可省略 `--ort-library`。'
                  '這次使用既有的 ORT 1.16.3 arm64 動態庫，其 SHA-256 詳見產物清單。', '',
                  '```sh',
                  'PYTHONPATH=src .venv/bin/python \\',
                  '  scripts/evaluation/tracker_pareto_reid_lat.py --ort-library "$TRACKER_ORT_LIBRARY"',
                  '```', '',
                  '| 檔案 | SHA-256 |', '| --- | --- |'])
    for name in ('summary.json', 'tau_sweep.json', 'latency_bench.json', 'fig_pareto_n3l.svg', 'fig_pareto_n3l.png', 'MANIFEST.md'):
        lines.append(f'| `{(out / name).as_posix()}` | `{N6.sha_file(out / name)}` |')
    lines.extend(['', f'凍結權重 SHA-256 `{bench["weights"]["sha256"]}`。'
                  f'評分 GT 的清單 SHA-256 `{summary["scoring"]["gt_list_sha256"]}`。'
                  '完整輸入、推論程式、參考影格與逐段列的雜湊見 JSON 和 MANIFEST。'])
    path.write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
