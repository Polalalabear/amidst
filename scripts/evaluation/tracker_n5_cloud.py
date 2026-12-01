"""#873 / #845, tracking-architecture step 8a (N5 with a cloud vision model). INFERENCE SIDE: never opens a Ground Truth file.

Preregistration: issue #873 (copied verbatim into ``docs/evaluation/TRACKER_N5_CLOUD_20261201.md`` §1-§8). Steps:

  sample   pairs E (reference crop vs N1 candidate, 1 Hz) and K (self-supervised P1 / N1 calibration pairs), chosen without GT
  dry-run  offline cost estimate over the sampled pairs (no network, no key) and the cumulative-ledger check (D359 / D413)
  ask      one call per pair and order (left/right swapped) through ``ApiGuard.run``; answers cached in ``answers.jsonl``
           (``--reader mock`` = deterministic stand-in, no network)
  apply    leave-one-family-out likelihood ratios from K, and the display-override rows N1+V / N1+V-raw (not N3: no belief feedback)

  python scripts/evaluation/tracker_n5_cloud.py sample --pack <e8-pack/pack> --evidence local/evidence \
      --frames-report docs/evaluation/tracker_n6_n5_20261130/frames.json --n1-arms <dir of tracker_n1.py --entry arms> --out <run>
  python scripts/evaluation/tracker_n5_cloud.py dry-run --out <run> --evidence local/evidence
  python scripts/evaluation/tracker_n5_cloud.py ask --reader openai --out <run> --pack ... --evidence ... --frames-report ...
  python scripts/evaluation/tracker_n5_cloud.py apply --reader openai --out <run> --pack ... --n1-arms <dir> --evidence ...

Every paid call goes through ``ApiGuard.run`` (caller ``tracker_n5_cloud``, ledger ``<run>/ledger/usage.jsonl``). The run's
guard total is min(30 USD group cap (D468), 90 USD - cumulative before the run) (review #878, high 2).
Only synthetic RGB crops are sent: no scene context, position, time, camera name, GT, renderer state or script text. Identity
stays UNCONFIRMED.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import io
import json
import math
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracker_n1 as N  # noqa: E402
import tracker_n6_appearance as A  # noqa: E402
import tracker_n6_frames as FR  # noqa: E402

SCHEMA = 'amidst.tracker-n5-cloud.v1'
CALLER = 'tracker_n5_cloud'
MODEL = 'gpt-6.1-terra'                     # D237 default
MAX_OUT = 1500                              # D468 (was 500 in the #873 draft; technical check: FINISH_length)
JPEG_QUALITY = 92
DETAIL = 'high'
GROUP_CAP_USD = 30.00                       # D468 (#873 §6 draft: 13)
LEDGER_BASELINE_USD = 48.22                 # D413 (RECONCILIATION_20261127.json)
LEDGER_BASELINE_AT = datetime(2026, 11, 27, 13, 30, tzinfo=timezone.utc)   # its effective_at, 21:30 +08:00
CUMULATIVE_CAP_USD = 90.0                   # D359
WORKERS = 4
FIRST_CHECK_N, FIRST_CHECK_MAX_BAD = 20, 8  # §7

# §2 sampling
QUERY_STRIDE = 5                            # 1 Hz
MIN_P = 0.02
TOP_K = 3
MIN_CROP_H = 20                             # rows of the rounded, clipped crop
CAL_STRIDE = 25                             # every 5 s
CAL_PER_CASE_TYPE = 12
CAL_TOTAL = 600
SEED = 845
# §1 picture
PANEL = (160, 320)
INNER = (150, 310)
GAP = 20
GREY = (128, 128, 128)
SYSTEM_PROMPT = ('You compare two person crops from fixed surveillance cameras in a synthetic 3D scene. The crops are low resolution '
                 'and upscaled. Several people may wear similar red clothes. Decide whether the LEFT crop and the RIGHT crop show the '
                 'same person, using any visible detail (build, clothing parts, bags, accessories, hair, trousers, shoes). If the crops '
                 'do not allow a judgement, answer CANNOT_TELL. Identity is UNCONFIRMED. Reply with a JSON object only: '
                 '{"answer": "SAME" | "DIFFERENT" | "CANNOT_TELL", "confidence": <number from 0 to 1: the probability that your '
                 'answer is correct; use 0.5 for CANNOT_TELL>}.')
USER_TEXT = 'LEFT = crop 1, RIGHT = crop 2.'
ANSWERS = ('SAME', 'DIFFERENT', 'CANNOT_TELL')
# §3 likelihood-ratio classes (on a pair's p_same) and clip
LR_CLASSES = ('DIFF_HIGH', 'DIFF_LOW', 'CT', 'SAME_LOW', 'SAME_HIGH')
LR_CLIP = 20.0
TAU_SHOW = N.PARAMS['tau_show']
CODE_FILES = ('scripts/evaluation/tracker_n5_cloud.py', 'scripts/evaluation/tracker_n1.py', 'scripts/evaluation/tracker_n6_appearance.py',
              'scripts/evaluation/tracker_n6_frames.py')


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha_file(path: Path) -> str:
    return sha(Path(path).read_bytes())


def dump_bytes(doc) -> bytes:
    return json.dumps(doc, sort_keys=True, allow_nan=False, separators=(',', ':'), ensure_ascii=False).encode()


def dump(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')


# ------------------------------------------------------------------------------------------------ crops (§1)
def crop_height(box) -> int:
    x0, y0, x1, y1 = A.pixel_box(box)
    return max(0, y1 - y0) if x1 > x0 else 0


def box_of(dets: dict, cam: str, detection_id: str) -> list[float]:
    return [float(v) for v in dets[cam][int(detection_id[1:]) - 1]['bbox']]


def representative(members: list[str], dets: dict) -> dict:
    """The member box with the largest box height; ties by camera id."""
    best = None
    for m in members:
        cam, did = m.split(':')
        box = box_of(dets, cam, did)
        key = (-(box[3] - box[1]), cam, did)
        if best is None or key < best[0]:
            best = (key, {'camera_id': cam, 'detection_id': did, 'box': box})
    return best[1]


def panel(crop):
    """One crop (H x W x 3 uint8) -> a 160 x 320 grey panel with the crop fitted (aspect kept, BICUBIC) inside 150 x 310."""
    from PIL import Image
    im = Image.fromarray(crop)
    s = min(INNER[0] / im.width, INNER[1] / im.height)
    w, h = max(1, round(im.width * s)), max(1, round(im.height * s))
    im = im.resize((w, h), Image.BICUBIC)
    out = Image.new('RGB', PANEL, GREY)
    out.paste(im, ((PANEL[0] - w) // 2, (PANEL[1] - h) // 2))
    return out


def compose(left, right):
    from PIL import Image
    out = Image.new('RGB', (2 * PANEL[0] + GAP, PANEL[1]), GREY)
    out.paste(panel(left), (0, 0))
    out.paste(panel(right), (PANEL[0] + GAP, 0))
    return out


def jpeg(image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format='JPEG', quality=JPEG_QUALITY)
    return buf.getvalue()


class Crops:
    """Frames behind the N6 frame manifests (``tracker_n6_scores.frame_pins``); returns the crop and the frame file's SHA-256."""

    def __init__(self, evidence: Path, frames_report: Path):
        import tracker_n6_scores as SC
        report = json.loads(Path(frames_report).read_bytes())
        if report['pack_manifest_sha256'] != FR.PACK_MANIFEST_SHA:
            raise SystemExit('FRAMES_REPORT_NOT_USABLE')
        self.accepted = set(report['accepted'])
        self.frames = SC.Frames(evidence, SC.frame_pins(evidence, report))
        self.frames_report_sha256 = sha_file(frames_report)

    def crop(self, case_id: str, spec: dict):
        key, _ = FR.frames_source(case_id)
        path = FR.frame_path(self.frames.evidence, case_id, spec['tick'], spec['camera_id'])
        frame = self.frames.load(case_id, spec['tick'], spec['camera_id'])
        rel = path.relative_to(self.frames.evidence / FR.ROOTS[key]).as_posix()
        return A.crop_of(frame, spec['box']).copy(), self.frames.pins[key][rel]


# ------------------------------------------------------------------------------------------------ sampling (§2)
def eval_pairs(case_id: str, family: str, ref: dict | None, beliefs: list[dict], ticks: dict) -> tuple[list[dict], dict]:
    """E: 1 Hz ticks after the target is acquired; observations with p_T >= 0.02, top 3 by p_T; representative box >= 20 rows."""
    out, n = [], {'query_ticks': 0, 'candidates': 0, 'too_small': 0}
    if ref is None:
        return out, n
    for b in beliefs:
        t = b['tick']
        if t % QUERY_STRIDE or b['target'] is None or b['target']['p_miss'] is None:
            continue
        n['query_ticks'] += 1
        cands = sorted([x for x in b['target']['assign'] if x['p'] >= MIN_P], key=lambda x: (-x['p'], x['members']))[:TOP_K]
        for k, x in enumerate(cands):
            n['candidates'] += 1
            rep = representative(x['members'], ticks[t]['dets'])
            if crop_height(rep['box']) < MIN_CROP_H:
                n['too_small'] += 1
                continue
            out.append({'pair_id': f'E|{case_id}|{t}|{k}', 'set': 'E', 'case_id': case_id, 'family': family, 'tick': t,
                        'members': sorted(x['members']), 'p_T': x['p'],
                        'a': {'role': 'reference', **ref}, 'b': {'role': 'candidate', 'tick': t, **rep}})
    return out, n


def calibration_pairs(case_id: str, family: str, rows: list[dict]) -> list[dict]:
    """K: P1 (cross-camera same person) and N1 (same camera, different person) of ``tracker_n6_appearance``, every 5 s, both boxes
    red with >= 20 rows; at most 12 per case and type (seeded sample)."""
    by_type = {'P1': [], 'N1': []}
    for r in rows:
        if r['tick'] % CAL_STRIDE:
            continue
        for typ, ka, kb in A.same_tick_pairs(r):
            if typ not in by_type:
                continue
            specs = []
            for key in (ka, kb):
                t, cam, did = key.split('|')
                d = r['dets'][cam][int(did[1:]) - 1]
                specs.append({'tick': int(t), 'camera_id': cam, 'detection_id': did, 'box': [float(v) for v in d['bbox']],
                              'color': d.get('color')})
            if any(s['color'] != 'red' or crop_height(s['box']) < MIN_CROP_H for s in specs):
                continue
            if typ == 'P1':
                specs.sort(key=lambda s: s['camera_id'])
            else:
                specs.sort(key=lambda s: (s['box'][0], s['detection_id']))
            by_type[typ].append(specs)
    out = []
    for typ in ('P1', 'N1'):
        cand = by_type[typ]
        if len(cand) > CAL_PER_CASE_TYPE:
            idx = sorted(random.Random(f'{SEED}|{case_id}|{typ}').sample(range(len(cand)), CAL_PER_CASE_TYPE))
            cand = [cand[i] for i in idx]
        for specs in cand:
            a, b = ({k: v for k, v in s.items() if k != 'color'} for s in specs)
            out.append({'pair_id': f"K|{case_id}|{typ}|{a['tick']}|{a['camera_id']}:{a['detection_id']}|{b['camera_id']}:{b['detection_id']}",
                        'set': 'K', 'type': typ, 'same': typ == 'P1', 'case_id': case_id, 'family': family, 'tick': a['tick'],
                        'a': a, 'b': b})
    return out


def load_n1(arms_dir: Path, case_id: str, report: dict) -> tuple[list[dict], list[dict]]:
    rows_raw = (arms_dir / 'N1' / f'{case_id}.rows.json').read_bytes()
    if sha(rows_raw) != report['arms']['N1'][case_id]['sha256']:
        raise SystemExit(f'N1_ROWS_SHA_MISMATCH {case_id}')
    beliefs = json.loads((arms_dir / 'N1' / f'{case_id}.beliefs.json').read_bytes())
    return json.loads(rows_raw)['rows'], beliefs


def sample(pack_root: Path, arms_dir: Path, out: Path) -> dict:
    pack = FR.Pack(pack_root)
    cases = pack.cases()
    arms_raw = (arms_dir / 'arms_report.json').read_bytes()
    report = json.loads(arms_raw)
    if report.get('gt_read'):
        raise SystemExit('N1_ARMS_READ_GT')
    pairs_e, pairs_k, counts, refs = [], [], {}, {}
    for cid in sorted(cases):
        m = cases[cid]
        rows = pack.rows(m['ticks'])
        b1 = json.loads(pack.read(m['b1_frozen']))['rows']
        _, beliefs = load_n1(arms_dir, cid, report)
        ref = A.reference_of(b1)
        refs[cid] = ref
        e, n = eval_pairs(cid, m['family'], ref, beliefs, {r['tick']: r for r in rows})
        pairs_e += e
        counts[cid] = {**n, 'E': len(e)}
        pairs_k += calibration_pairs(cid, m['family'], rows)
    if len(pairs_k) > CAL_TOTAL:
        keep = set(random.Random(SEED).sample(range(len(pairs_k)), CAL_TOTAL))
        pairs_k = [p for i, p in enumerate(pairs_k) if i in keep]
    doc = {'schema': SCHEMA + '.pairs', 'identity': 'UNCONFIRMED', 'gt_read': False,
           'inputs': {'pack_manifest_sha256': FR.PACK_MANIFEST_SHA, 'n1_arms_report_sha256': sha(arms_raw)},
           'code_sha256': {p: sha_file(ROOT / p) for p in CODE_FILES}, 'references': refs, 'counts': counts,
           'totals': {'E': len(pairs_e), 'K': len(pairs_k), 'K_P1': sum(p['type'] == 'P1' for p in pairs_k),
                      'K_N1': sum(p['type'] == 'N1' for p in pairs_k),
                      'E_too_small': sum(c['too_small'] for c in counts.values()),
                      'E_candidates': sum(c['candidates'] for c in counts.values()),
                      'query_ticks': sum(c['query_ticks'] for c in counts.values())},
           'pairs': pairs_e + pairs_k}
    out.mkdir(parents=True, exist_ok=True)
    (out / 'pairs.json').write_bytes(dump_bytes(doc))
    return doc


# ------------------------------------------------------------------------------------------------ cost (§6)
def estimate_prompt_tokens(size: tuple[int, int] = (2 * PANEL[0] + GAP, PANEL[1])) -> int:
    w, h = size
    s = min(1.0, 2048 / max(w, h)); w, h = w * s, h * s
    s = min(1.0, 768 / min(w, h)); w, h = w * s, h * s
    img = 85 + 170 * math.ceil(w / 512) * math.ceil(h / 512)
    return (len(SYSTEM_PROMPT) + len(USER_TEXT)) // 3 + img + 20


def prices() -> dict:
    t = json.loads((ROOT / 'configs/agent_eval/wp5_price_table_v1.json').read_text())['models']
    return {v['api_model_id']: {'input_usd_per_mtok': v['input_usd_per_mtok'], 'output_usd_per_mtok': v['output_usd_per_mtok']}
            for v in t.values()}


def guard_config(max_usd: float = GROUP_CAP_USD):
    from amidst.q1q5 import api_budget as ab
    return ab.GuardConfig(enabled=True, max_usd_total=max_usd, max_usd_per_day=max_usd, max_calls_per_day=5000, max_usd_per_call=0.01,
                          max_tokens_per_call=4000, max_calls_per_min=60, prices=prices())


def cumulative_since_baseline(evidence: Path, exclude: Path | None = None) -> dict:
    """D413: 48.22 + every non-denied ledger row under local/evidence after the reconciliation's effective_at."""
    total, rows = 0.0, 0
    for p in sorted(glob.glob(str(Path(evidence) / '**' / 'usage.jsonl'), recursive=True)):
        if exclude is not None and Path(p).resolve().is_relative_to(Path(exclude).resolve()):
            continue
        for line in Path(p).read_text().splitlines():
            try:
                r = json.loads(line)
                ts = datetime.strptime(r['ts'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
            except (ValueError, KeyError, TypeError):
                continue
            if r.get('outcome') != 'DENIED' and isinstance(r.get('est_cost_usd'), (int, float)) and ts > LEDGER_BASELINE_AT:
                total += r['est_cost_usd']
                rows += 1
    return {'baseline_usd': LEDGER_BASELINE_USD, 'new_rows': rows, 'new_usd': round(total, 4),
            'current_usd': round(LEDGER_BASELINE_USD + total, 4), 'current_usd_exact': LEDGER_BASELINE_USD + total}


def runtime_cap(cumulative_usd: float) -> float:
    """The guard's total for this run = min(group cap, 90 - cumulative before it); the guard adds this run's own ledger
    (review #878, high 2). ``cumulative_usd`` is the unrounded total excluding this run's ledger
    (``cumulative_since_baseline(..., exclude=out)['current_usd_exact']``); the result is rounded down to 1e-6 USD."""
    return max(0.0, math.floor(min(GROUP_CAP_USD, CUMULATIVE_CAP_USD - cumulative_usd) * 1e6) / 1e6)


def openai_guard(out: Path, evidence: Path):
    """The CLI's guard for ``ask --reader openai``: dry-run first (stop when over a cap), then ApiGuard with the runtime cap."""
    from amidst.q1q5 import api_budget as ab
    pre = dry_run(out, evidence)
    if not (pre['within_group_cap'] and pre['cumulative']['within_cap']):
        raise SystemExit(f"DRY_RUN_OVER_CAP {pre['worst_case']['est_total_usd']} / cumulative {pre['cumulative']['after_worst_usd']}")
    cap = runtime_cap(pre['cumulative']['current_usd_exact'])
    return ab.ApiGuard(guard_config(cap), usage_dir=out / 'ledger'), cap


def dry_run(out: Path, evidence: Path) -> dict:
    from amidst.q1q5 import api_budget as ab
    doc = json.loads((out / 'pairs.json').read_bytes())
    calls = 2 * len(doc['pairs']) + 5
    est = estimate_prompt_tokens()
    p = prices()
    worst = ab.estimate_run(questions=calls, model=MODEL, avg_prompt_tokens=est, avg_output_tokens=MAX_OUT, prices=p,
                            config=guard_config())
    typical = ab.estimate_run(questions=calls, model=MODEL, avg_prompt_tokens=est, avg_output_tokens=90, prices=p)
    cum = cumulative_since_baseline(evidence, exclude=out)
    res = {'model': MODEL, 'pairs': doc['totals'], 'calls_max': calls, 'est_prompt_tokens': est, 'max_out': MAX_OUT,
           'worst_case': worst, 'typical_out_90': typical, 'group_cap_usd': GROUP_CAP_USD,
           'within_group_cap': worst['est_total_usd'] <= GROUP_CAP_USD,
           'cumulative': {**cum, 'after_worst_usd': round(cum['current_usd'] + worst['est_total_usd'], 4), 'cap_usd': CUMULATIVE_CAP_USD,
                          'within_cap': cum['current_usd_exact'] + worst['est_total_usd'] <= CUMULATIVE_CAP_USD}}
    dump(out / 'PRECHECK.json', res)
    return res


# ------------------------------------------------------------------------------------------------ asking (§1)
def parse_text(text) -> dict:
    """Model text -> {status, answer, confidence}. VALID needs a JSON object (first ``{...}``) whose ``answer`` is one of three."""
    s = text.strip() if isinstance(text, str) else ''
    obj = None
    for cand in (s, s[s.find('{'):s.rfind('}') + 1] if '{' in s and '}' in s else None):
        if not cand:
            continue
        try:
            obj = json.loads(cand)
            break
        except ValueError:
            continue
    if not isinstance(obj, dict) or obj.get('answer') not in ANSWERS:
        return {'status': 'INVALID', 'answer': None, 'confidence': None}
    c = obj.get('confidence')
    conf = float(c) if isinstance(c, (int, float)) and not isinstance(c, bool) and 0.0 <= float(c) <= 1.0 else None
    return {'status': 'VALID', 'answer': obj['answer'], 'confidence': conf}


def p_same_of(answer: str, conf: float | None) -> float:
    """§1: SAME c -> max(c, .5); DIFFERENT c -> 1 - max(c, .5); CANNOT_TELL -> .5; missing confidence -> .75 / .25."""
    if answer == 'CANNOT_TELL':
        return 0.5
    c = 0.75 if conf is None else max(conf, 0.5)
    return c if answer == 'SAME' else 1.0 - c


def oai_body(data_url: str) -> dict:
    return {'model': MODEL, 'max_completion_tokens': MAX_OUT, 'response_format': {'type': 'json_object'},
            'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                         {'role': 'user', 'content': [{'type': 'text', 'text': USER_TEXT},
                                                      {'type': 'image_url', 'image_url': {'url': data_url, 'detail': DETAIL}}]}]}


APPLY_RECEIPT_VERSION = 3   # apply.json format; the scorer accepts only this one (review #878, round 4)


class GuardDenied(BaseException):
    """ApiGuard refused a call: stop the run (§7)."""


class Stopped(BaseException):
    """The run was stopped (a guard denial elsewhere): send nothing more, not even a retry (review #878, high 1)."""


class SendGate:
    """Stop flag and in-flight register under one lock (review #878, rounds 3-4).

    Semantics ("no new send" = no new registration): once the gate is set, no attempt completes ``begin`` (registration),
    which happens before ``ApiGuard.run`` and takes the same lock as ``set`` (called by the side a guard refused). An attempt
    registered before that is in flight and may go through ``guard.run`` and the post; there are at most ``workers`` such
    attempts, and the guard still checks each one (let through = within budget, refused = refused). A cancelled attempt never
    reaches ``ApiGuard.run``, so it leaves no ledger row and no charge. ``registered`` counts successful registrations.
    Drop-in for the ``threading.Event`` calls used here (``set`` / ``is_set``)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._stopped = False
        self.in_flight = 0
        self.registered = 0

    def begin(self) -> bool:
        with self._lock:
            if self._stopped:
                return False
            self.in_flight += 1
            self.registered += 1
            return True

    def end(self) -> None:
        with self._lock:
            self.in_flight -= 1

    def set(self) -> None:
        with self._lock:
            self._stopped = True

    def is_set(self) -> bool:
        with self._lock:
            return self._stopped


def openai_reader(guard, post=None, retries: int = 1, stop: SendGate | None = None):
    """One guarded call per picture (one retry on transport errors only; each attempt is charged by the guard).
    Every attempt, retries included, first registers with ``stop`` (a ``SendGate``): once the gate is set no new send
    starts; registered requests may finish. A refusal sets the gate itself, under the same lock."""
    import base64
    from amidst.evaluation import e8b_vispatrol as E8B
    post = post or E8B.openai_post
    est = estimate_prompt_tokens()

    def read(jpeg_bytes: bytes) -> dict:
        body = oai_body('data:image/jpeg;base64,' + base64.b64encode(jpeg_bytes).decode('ascii'))
        last = None
        for attempt in range(1, retries + 2):
            if stop is not None and not stop.begin():
                raise Stopped()                            # before the guard: no reservation, no ledger row
            t0 = time.perf_counter()
            try:
                res = guard.run(CALLER, MODEL, est, MAX_OUT, lambda: E8B._unpack(post(body)))
            except (OSError, TimeoutError, RuntimeError) as exc:
                last = f'{type(exc).__name__}: {str(exc)[:120]}'
                continue
            finally:
                if stop is not None:
                    stop.end()
            if not res.allowed:
                if stop is not None:
                    stop.set()
                raise GuardDenied(str(res.reason))
            data, api_s = res.value, time.perf_counter() - t0
            ch = (data.get('choices') or [{}])[0]
            usage = data.get('usage') or {}
            text = (ch.get('message') or {}).get('content')
            top = {'model': data.get('model') or MODEL, 'finish_reason': ch.get('finish_reason'),
                   'prompt_tokens': usage.get('prompt_tokens'), 'completion_tokens': usage.get('completion_tokens'),
                   'reasoning_tokens': (usage.get('completion_tokens_details') or {}).get('reasoning_tokens'),
                   'cost_usd': res.est_cost_usd, 'api_s': round(api_s, 4), 'attempts': attempt,
                   'raw_text': text[:2000] if isinstance(text, str) else None}
            if top['finish_reason'] != 'stop':
                return {**top, 'status': 'ERROR', 'error': f"FINISH_{top['finish_reason']}", 'answer': None, 'confidence': None}
            return {**top, **parse_text(text)}
        return {'status': 'ERROR', 'error': last, 'answer': None, 'confidence': None, 'attempts': retries + 1}
    return read


def mock_reader(jpeg_bytes: bytes) -> dict:
    """Deterministic stand-in (tests, pipeline check): the answer is a function of the picture bytes only."""
    h = int(sha(jpeg_bytes)[:8], 16)
    ans = ANSWERS[h % 3]
    conf = 0.5 if ans == 'CANNOT_TELL' else 0.5 + (h >> 4) % 50 / 100
    return {'model': 'mock', 'finish_reason': 'stop', 'cost_usd': 0.0, 'api_s': 0.0, 'attempts': 1,
            'raw_text': json.dumps({'answer': ans, 'confidence': conf}), **parse_text(json.dumps({'answer': ans, 'confidence': conf}))}


def jobs_of(pairs: list[dict]) -> list[tuple[dict, int]]:
    """Order 0 = A left (the reference for E), order 1 = swapped. Calibration pairs first (the technical check uses K only)."""
    ordered = [p for p in pairs if p['set'] == 'K'] + [p for p in pairs if p['set'] == 'E']
    return [(p, o) for p in ordered for o in (0, 1)]


def pair_fp(p: dict) -> str:
    """Fingerprint of what a pair asks about (case and both boxes): a cached answer counts only for the same pair (review #878, 7)."""
    return sha(json.dumps({'case_id': p['case_id'], 'a': p['a'], 'b': p['b']}, sort_keys=True).encode())


def legacy_rejects(path: Path, reader: str, pairs: list[dict], crops) -> set:
    """Records without ``pair_fp`` (written before review #878) count only if their picture SHA-256 equals the picture
    rebuilt from the pair now; returns the (pair_id, order, image_sha256) of those that do not (review #878, 7a)."""
    by_id = {p['pair_id']: p for p in pairs}
    bad = set()
    if not path.is_file():
        return bad
    for line in path.read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get('reader') != reader or 'pair_fp' in r:
            continue
        key = (r['pair_id'], r['order'], r.get('image_sha256'))
        if r['pair_id'] not in by_id or sha(picture(crops, by_id[r['pair_id']], r['order'])[0]) != r.get('image_sha256'):
            bad.add(key)
    return bad


def has_legacy(path: Path, reader: str) -> int:
    """How many of ``reader``'s records in the file have no ``pair_fp`` (any line, not only the last per key)."""
    n = 0
    if path.is_file():
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            n += r.get('reader') == reader and 'pair_fp' not in r
    return n


def load_answers(path: Path, reader: str | None = None, pairs: list[dict] | None = None, reject: set | None = None) -> dict:
    """(pair_id, order) -> last record. With ``reader``, only that reader's records; with ``pairs``, a record carrying a
    ``pair_fp`` counts only if it equals the pair's (records written before the fingerprint existed have none)."""
    fps = None if pairs is None else {p['pair_id']: pair_fp(p) for p in pairs}
    out = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if reader is not None and r.get('reader') != reader:
                continue
            if fps is not None and (r['pair_id'] not in fps or ('pair_fp' in r and r['pair_fp'] != fps[r['pair_id']])):
                continue
            if reject and 'pair_fp' not in r and (r['pair_id'], r['order'], r.get('image_sha256')) in reject:
                continue                                   # only records without a fingerprint can be rejected
            out[(r['pair_id'], r['order'])] = r
    return out


def picture(crops: Crops, p: dict, order: int) -> tuple[bytes, str, str]:
    ca, fa = crops.crop(p['case_id'], p['a'])
    cb, fb = crops.crop(p['case_id'], p['b'])
    left, right = (ca, cb) if order == 0 else (cb, ca)
    return jpeg(compose(left, right)), fa, fb


def ask(out: Path, crops: Crops, reader, *, reader_name: str, limit: int | None = None, workers: int = WORKERS,
        jobs_filter=None, stop: SendGate | None = None) -> dict:
    doc = json.loads((out / 'pairs.json').read_bytes())
    path = out / 'answers.jsonl'
    reject = legacy_rejects(path, reader_name, doc['pairs'], crops)
    done = load_answers(path, reader=reader_name, pairs=doc['pairs'], reject=reject)
    jobs = [j for j in jobs_of(doc['pairs']) if (j[0]['pair_id'], j[1]) not in done]
    if jobs_filter is not None:
        jobs = [j for j in jobs if jobs_filter(j)]
    if limit is not None:
        jobs = jobs[:limit]
    stop = stop if stop is not None else SendGate()
    lock, results = threading.Lock(), []

    def one(job):
        if stop.is_set():
            return None
        p, order = job
        pic, fa, fb = picture(crops, p, order)
        if stop.is_set():                                  # cropping takes time: check again right before sending
            return None
        try:
            r = reader(pic)
        except Stopped:
            return None
        except GuardDenied as exc:
            stop.set()
            return {'denied': str(exc)}
        rec = {'pair_id': p['pair_id'], 'order': order, 'reader': reader_name, 'pair_fp': pair_fp(p), 'image_sha256': sha(pic), 'image_bytes': len(pic),
               'frames_sha256': {'a': fa, 'b': fb}, **r,
               'p_same': p_same_of(r['answer'], r['confidence']) if r.get('status') == 'VALID' else None}
        with lock:
            with open(path, 'a', encoding='utf-8') as fh:
                fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + '\n')
            results.append(rec)
        return rec

    denied = None
    head, tail = jobs[:FIRST_CHECK_N], jobs[FIRST_CHECK_N:]
    for j in head:                                         # the first 20 run one by one (§7 first check)
        r = one(j)
        if r and 'denied' in r:
            denied = r['denied']
            break
    first = load_answers(path, reader=reader_name, pairs=doc['pairs'], reject=reject)
    first_recs = [first[k] for k in [(j[0]['pair_id'], j[1]) for j in jobs_of(doc['pairs'])] if k in first][:FIRST_CHECK_N]
    bad = sum(r['status'] != 'VALID' for r in first_recs)
    if len(first_recs) >= FIRST_CHECK_N and bad >= FIRST_CHECK_MAX_BAD:
        dump(out / 'FIRST_CHECK_FAILED.json', {'bad': bad, 'n': len(first_recs), 'records': first_recs})
        raise SystemExit(f'FIRST_CHECK_TOO_MANY_FAILURES {bad}/{len(first_recs)}: fix only parsing / transport, rerun as r1b')
    if denied is None and tail:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for r in ex.map(one, tail):
                if r and 'denied' in r:
                    denied = denied or r['denied']
    allrecs = load_answers(path, reader=reader_name, pairs=doc['pairs'], reject=reject)
    status = {}
    for r in allrecs.values():
        status[r['status']] = status.get(r['status'], 0) + 1
    return {'asked_now': len(results), 'answers_total': len(allrecs), 'status': status, 'stopped': denied,
            'first_check': {'n': len(first_recs), 'bad': bad}}


# ------------------------------------------------------------------------------------------------ likelihood ratios (§3)
def pair_p_same(answers: dict, pair_id: str) -> float | None:
    vs = [answers[(pair_id, o)]['p_same'] for o in (0, 1) if (pair_id, o) in answers and answers[(pair_id, o)]['status'] == 'VALID']
    return sum(vs) / len(vs) if vs else None


def lr_class(p: float) -> str:
    """§3 class edges, judged on p rounded to 9 decimals so float noise (e.g. 1 - 0.55 = 0.44999999999999996) cannot move a
    pair across an edge (review #878, 6)."""
    p = round(p, 9)
    if p <= 0.20:
        return 'DIFF_HIGH'
    if p < 0.45:
        return 'DIFF_LOW'
    if p <= 0.55:
        return 'CT'
    if p < 0.80:
        return 'SAME_LOW'
    return 'SAME_HIGH'


def fit_lr(k_pairs: list[dict], answers: dict) -> dict:
    """Class LR from K: [(n_same,k + .5)/(N_same + 2.5)] / [(n_diff,k + .5)/(N_diff + 2.5)], clipped to [1/20, 20]."""
    n = {True: {c: 0 for c in LR_CLASSES}, False: {c: 0 for c in LR_CLASSES}}
    for p in k_pairs:
        ps = pair_p_same(answers, p['pair_id'])
        if ps is not None:
            n[p['same']][lr_class(ps)] += 1
    ns, nd = sum(n[True].values()), sum(n[False].values())
    lr = {}
    for c in LR_CLASSES:
        v = ((n[True][c] + 0.5) / (ns + 2.5)) / ((n[False][c] + 0.5) / (nd + 2.5))
        lr[c] = min(LR_CLIP, max(1 / LR_CLIP, v))
    return {'lr': lr, 'counts_same': n[True], 'counts_diff': n[False], 'n_same': ns, 'n_diff': nd}


def raw_lr(p: float) -> float:
    if p >= 1.0:
        return LR_CLIP
    return min(LR_CLIP, max(1 / LR_CLIP, p / (1.0 - p)))


def override_case(n1_rows: list[dict], beliefs: list[dict], ticks: dict, lr_of: dict) -> tuple[list[dict], list[dict]]:
    """§4 display override at the 1 Hz ticks: p'(j) = p_T(j) LR_j / Z (unasked observations LR 1); show the best if p' >= tau_show.
    ``lr_of`` maps (tick, sorted members tuple) -> LR. Returns the rows and a per-tick log. No feedback into the N1 belief."""
    out, log = [], []
    shown_cam = None                                       # the camera of the proxy's own last displayed box (review #878, high 3)

    def keep(r):
        nonlocal shown_cam
        out.append(r)
        if r['tracking'].get('box') is not None:
            shown_cam = r['tracking']['active_cam']
    for row, b in zip(n1_rows, beliefs, strict=True):
        t = row['tick']
        if t % QUERY_STRIDE or b['target'] is None or b['target']['p_miss'] is None:
            keep(row)
            continue
        assign = b['target']['assign']
        w = [(x['p'] * lr_of.get((t, tuple(sorted(x['members']))), 1.0), x) for x in assign]
        z = b['target']['p_miss'] + sum(v for v, _ in w)
        best = max(w, key=lambda vx: vx[0]) if w else None          # ties: the first in the belief's observation order
        post = best[0] / z if best and z > 0 else 0.0
        tr = row['tracking']
        if best is not None and post >= TAU_SHOW:
            members = set(best[1]['members'])
            obs = next(o for o in N.merge_observations(ticks[t]['cands'])
                       if {f"{m['camera_id']}:{m['detection_id']}" for m in o['members']} == members)
            cams = {m['camera_id']: m['detection_id'] for m in obs['members']}
            dets = ticks[t]['dets']
            cam = shown_cam if shown_cam in cams else max(sorted(cams), key=lambda c: box_of(dets, c, cams[c])[3] - box_of(dets, c, cams[c])[1])
            new = {'state': 'TRACKING', 'active_cam': cam, 'est_xy': [N.r6(obs['xy'][0]), N.r6(obs['xy'][1])], 'lost_ticks': 0,
                   'box': box_of(dets, cam, cams[cam])}
            changed = tr.get('box') != new['box'] or tr.get('lost_ticks') != 0
        else:
            new = tr if tr.get('box') is None else {'state': 'TRACKING', 'active_cam': tr['active_cam'], 'est_xy': b['target']['mu'],
                                                     'lost_ticks': 1, 'box': None}
            changed = tr.get('box') is not None
        keep({**row, 'tracking': new, 'decision_source': 'N1_JOINT+N5_OVERRIDE' if changed else row['decision_source']})
        log.append({'tick': t, 'n1_shown': tr.get('box') is not None, 'shown': new.get('box') is not None, 'changed': changed,
                    'best_post': round(post, 6)})
    return out, log


def lr_tables(pairs: list[dict], answers: dict) -> dict:
    """Leave-one-family-out class LR for every family, and per E pair: p_same, class, LR (calibrated) and LR (raw)."""
    k = [p for p in pairs if p['set'] == 'K']
    fams = sorted({p['family'] for p in pairs})
    fits = {f: fit_lr([p for p in k if p['family'] != f], answers) for f in fams}
    per_pair = {}
    for p in pairs:
        if p['set'] != 'E':
            continue
        ps = pair_p_same(answers, p['pair_id'])
        per_pair[p['pair_id']] = {'p_same': ps, 'class': None if ps is None else lr_class(ps),
                                  'lr': 1.0 if ps is None else fits[p['family']]['lr'][lr_class(ps)],
                                  'lr_raw': 1.0 if ps is None else raw_lr(ps)}
    return {'fits': fits, 'pairs': per_pair, 'all_families': fit_lr(k, answers)}


def lr_maps(pairs: list[dict], per_pair: dict, field: str) -> dict:
    """case -> {(tick, members): LR} for the override."""
    out = {}
    for p in pairs:
        if p['set'] == 'E':
            out.setdefault(p['case_id'], {})[(p['tick'], tuple(p['members']))] = per_pair[p['pair_id']][field]
    return out


def apply(out: Path, pack_root: Path, arms_dir: Path, reader: str, crops=None) -> dict:
    """``reader`` must be named; records without ``pair_fp`` need ``crops`` to check their picture (review #878, 7a/7b)."""
    doc = json.loads((out / 'pairs.json').read_bytes())
    pairs = doc['pairs']
    path = out / 'answers.jsonl'
    legacy = has_legacy(path, reader)
    if legacy and crops is None:
        raise SystemExit(f'LEGACY_ANSWERS_NEED_EVIDENCE {legacy}: pass --evidence to check their pictures')
    reject = legacy_rejects(path, reader, pairs, crops) if legacy else set()
    answers = load_answers(path, reader=reader, pairs=pairs, reject=reject)
    missing = [(p['pair_id'], o) for p, o in jobs_of(pairs) if (p['pair_id'], o) not in answers]
    tables = lr_tables(pairs, answers)
    pack = FR.Pack(pack_root)
    cases = pack.cases()
    report = json.loads((arms_dir / 'arms_report.json').read_bytes())
    arms = {}
    for arm, field in (('N1+V', 'lr'), ('N1+V-raw', 'lr_raw')):
        maps = lr_maps(pairs, tables['pairs'], field)
        arms[arm] = {}
        for cid in sorted(cases):
            rows, beliefs = load_n1(arms_dir, cid, report)
            ticks = {r['tick']: r for r in pack.rows(cases[cid]['ticks'])}
            new, log = override_case(rows, beliefs, ticks, maps.get(cid, {}))
            raw = dump_bytes({'arm': arm, 'case_id': cid, 'identity': 'UNCONFIRMED', 'rows': new})
            (out / 'arms' / arm).mkdir(parents=True, exist_ok=True)
            (out / 'arms' / arm / f'{cid}.rows.json').write_bytes(raw)
            arms[arm][cid] = {'sha256': sha(raw), 'changed_ticks': sum(x['changed'] for x in log),
                              'shown_1hz': sum(x['shown'] for x in log), 'n1_shown_1hz': sum(x['n1_shown'] for x in log)}
    res = {'schema': SCHEMA + '.apply', 'receipt_version': APPLY_RECEIPT_VERSION, 'identity': 'UNCONFIRMED', 'gt_read': False,
           'reader': reader,
           'answers_without_pair_fp': sum('pair_fp' not in r for r in answers.values()), 'legacy_rejected': [list(k) for k in sorted(reject, key=lambda k: (k[0], k[1], str(k[2])))],
           'inputs': {'pairs_sha256': sha_file(out / 'pairs.json'), 'answers_sha256': sha_file(out / 'answers.jsonl'),
                      'n1_arms_report_sha256': sha_file(arms_dir / 'arms_report.json')},
           'code_sha256': {p: sha_file(ROOT / p) for p in CODE_FILES}, 'missing_answers': len(missing),
           'lr': {'fits_leave_one_family_out': tables['fits'], 'all_families_description': tables['all_families']},
           'pairs': tables['pairs'], 'arms': arms}
    (out / 'apply.json').write_bytes(dump_bytes(res))
    return res


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step', choices=['sample', 'dry-run', 'ask', 'apply'])
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--pack', type=Path)
    ap.add_argument('--evidence', type=Path)
    ap.add_argument('--frames-report', type=Path, default=ROOT / 'docs/evaluation/tracker_n6_n5_20261130/frames.json')
    ap.add_argument('--n1-arms', type=Path)
    ap.add_argument('--reader', choices=['mock', 'openai'], help='required for ask and apply (review #878, 7b)')
    ap.add_argument('--limit', type=int, help='ask at most this many (technical check: --limit 5)')
    ap.add_argument('--workers', type=int, default=WORKERS)
    a = ap.parse_args(argv)
    if a.step in ('ask', 'apply') and a.reader is None:
        ap.error('--reader is required for ask and apply')
    if a.step == 'sample':
        doc = sample(a.pack, a.n1_arms, a.out)
        print(json.dumps(doc['totals'], indent=1))
    elif a.step == 'dry-run':
        print(json.dumps(dry_run(a.out, a.evidence), indent=1))
    elif a.step == 'ask':
        crops = Crops(a.evidence, a.frames_report)
        stop = SendGate()
        if a.reader == 'openai':
            guard, cap = openai_guard(a.out, a.evidence)
            print(json.dumps({'runtime_guard_max_usd_total': cap}))
            reader = openai_reader(guard, stop=stop)
        else:
            reader = mock_reader
        res = ask(a.out, crops, reader, reader_name=a.reader, limit=a.limit, workers=a.workers, stop=stop)
        print(json.dumps(res, indent=1))
        return 3 if res['stopped'] else 0
    else:
        res = apply(a.out, a.pack, a.n1_arms, reader=a.reader, crops=Crops(a.evidence, a.frames_report) if a.evidence else None)
        print(json.dumps({'missing_answers': res['missing_answers'], 'lr_all': res['lr']['all_families_description'],
                          'arms': {k: {'changed': sum(c['changed_ticks'] for c in v.values())} for k, v in res['arms'].items()}},
                         indent=1))
        if res['missing_answers']:
            print(f"MISSING_ANSWERS {res['missing_answers']}", file=sys.stderr)
            return 4
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
