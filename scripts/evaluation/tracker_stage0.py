"""#845 / D451 stage 0: where rule B1's errors come from, and N4, the gain upper bound of an Agent that answers truthfully.

SCORING SIDE: this script reads Ground Truth (``gt-boxes/<case>.a-log.json``); nothing under ``src/`` imports it. The definitions
are preregistered in ``docs/evaluation/TRACKER_FIRST_REDESIGN_20261130.md`` §7 and are not tuned here. No model, detector, render
or paid call: the closed loops replay the frozen detections of the E8 pack through the unchanged LIVE tracker. Output has no
timestamps, so the same inputs give the same bytes. Identity stays UNCONFIRMED.

  python scripts/evaluation/tracker_stage0.py --pack <e8-pack/pack> --mac-index <mac_index.json> --out <dir> [--gt-dir <root> ...]
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import hashlib
import json
import math
import sys
import types
from collections import Counter, defaultdict, deque
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import e3_f4_score as F4  # noqa: E402
from e6_verdict_run import window_ticks  # noqa: E402

from amidst.evaluation import e6_verdict as V  # noqa: E402
from amidst.evaluation import e8_handoff as H  # noqa: E402
from amidst.evaluation import e8_score as S8  # noqa: E402
from amidst.live_mode import tracker as live_tracker  # noqa: E402

SCHEMA = 'amidst.tracker-stage0.v1'
SCORER = ROOT / 'src' / 'amidst' / 'evaluation' / 'e3_scoring.py'
B1_GRAPH = ROOT / 'configs/q1q5/graphs/r004/camera_graph_v3.json'          # the graph the frozen B1 b-logs were run with
CLASS_GRAPH = ROOT / 'configs/q1q5/graphs/r004/camera_graph_v3_1.json'     # the graph of the error categories (§7.3)
PACK_MANIFEST_SHA = 'e55638ad11b84d0e38d05939539a43a13884405e567efa678b922b3793b983be'
MAC_INDEX_SHA = '403718ac45cb4f3b804cae79aa6cbd0eb195c1ad5e69a679b0f05d4178548e7a'
B1_GRAPH_SHA = '9896be113bf6e2b5f2d9344f1227484674fda2c2bb983d32a70d8ffcc4adfc7e'
CLASS_GRAPH_SHA = 'e250413a0d0a2aeb61bd98bb1763236b1e39127f919cee1ee3ca3bd906b78409'
# The same 28-line list for the approved §7.7 set: 16 rebuilt E3 files (e3_gt_rebuild.mjs, deterministic) + 12 E6 originals.
REBUILT_GT_LIST_SHA = 'd29f30614cbf9c65d424715fce03ede8d892c3517b0df65bffc505104d1bfb69'
NO_CATALOG_FILE = Path('/dev/null/calibration-is-passed-in-memory')       # cannot exist: a replay that re-read a file would fail
CODE_FILES = ('scripts/evaluation/tracker_stage0.py', 'src/amidst/evaluation/e8_handoff.py', 'src/amidst/evaluation/e8_requests.py',
              'scripts/evaluation/e3_f4_run.py', 'scripts/evaluation/e3_f4_score.py', 'src/amidst/live_mode/server.py',
              'src/amidst/live_mode/tracker.py', 'scripts/evaluation/e3_gt_rebuild.mjs')
GT_LIST_SHA = 'bea9a8fe84d8b3ce30c08f1e339ce9e29f53e78b4f068b431a229d2eefb06f8f'  # 28 'case_id sha256' lines (E8 r1)
E8_B1 = {'follow_rate': 0.7534, 'wrong_person_s': 130.2, 'wrong_camera_s': 84.4, 'lost_s': 138.4, 'false_lock_s': 117.2,
         'dp_correct': 62, 'dp_n': 116}
REBUILT_KIND = 'REBUILT_NOT_PINNED_ORIGINAL'            # provenance.kind written by e3_gt_rebuild.mjs (§7.7)
F4_REPORT_SHA = '90edd70194db3fc9127286a5a8aadb8774588ad42feba11b1bc731049b31825c'   # frozen E3 scores (F4_E3_REPORT_658.md §10)
GT_PIN_FILES = ('configs/evaluation/e3_live_cases_v1.json', 'configs/evaluation/e3_reappearances_v1.json',
                'configs/evaluation/e6_scenarios_frozen_v1.json')

TICK_US, TICK_S, SIZE = 200_000, 0.2, (320, 180)
TARGET, SAME_COLOR, OTHER_COLOR = 'T', ('A', 'B'), ('C',)
NEAR_M = 1.5               # = e3_f4_run box radius / e8 MERGE_M: the system's own "same person" tolerance
V_MAX = 2.5                # m/s, frontend/live-mode/src/sim.mjs RUN (fastest any actor can move)
OVERLAP_IOU = 0.05         # = e8_requests.OVERLAP_MIN_IOU
ENTRY = 'CAM_ENTRY'        # not in the camera graph (D74): joined through footprint overlap
WC_CATEGORIES = ('NO_ANCHOR', 'GRAPH_UNREACHABLE', 'TOO_FAST', 'POSSIBLE')
WP_CATEGORIES = ('SAME_COLOR_A', 'SAME_COLOR_B', 'OTHER_C', 'NONE')
WC_VARIANTS = {'primary': {}, 'S1_chain': {'chain': True}, 'S2_vmax_2.1': {'v_max': 2.1}, 'S3_tol_0': {'tol_m': 0.0},
               'S3_tol_3': {'tol_m': 3.0}, 'S4_episode_first': {'episode_first': True}}
ARMS = {'ORACLE_PERFECT': ('perfect', None), 'ORACLE_TOP2': ('top2', None),
        'ORACLE_PERFECT@AMBIGUOUS_ONLY': ('perfect', 'AMBIGUOUS'), 'ORACLE_TOP2@AMBIGUOUS_ONLY': ('top2', 'AMBIGUOUS')}
SUM_KEYS = ('wrong_person_s', 'wrong_person_only_s', 'wrong_camera_s', 'lost_s', 'false_lock_s', 'visible_ticks')


def sha_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seconds(ticks: int) -> float:
    return round(ticks * TICK_S, 1)


def share(part: float, whole: float) -> float | None:
    return round(part / whole, 4) if whole else None


def read_pinned(path: Path, want_sha: str, code: str) -> bytes:
    """Read a file once and return the very bytes that were hashed, so what gets parsed is what was checked."""
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != want_sha:
        raise SystemExit(f'{code} {Path(path).name}')
    return raw


def load_scorer(path: Path = SCORER, want_sha: str = F4.SCORER_SHA):
    """The pinned scorer (acacce39...) executed from the bytes that were hashed."""
    raw = read_pinned(path, want_sha, 'SCORER_SHA_MISMATCH')
    module = types.ModuleType('e3_scoring_pinned')
    sys.modules[module.__name__] = module                    # dataclasses need the module registered
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


@contextlib.contextmanager
def calibration(cameras: list):
    """``e3_f4_run.replay`` loads the camera catalog by path on every call; hand it the verified calibration instead."""
    original = live_tracker.load_cameras
    live_tracker.load_cameras = lambda arg=None: copy.deepcopy(cameras)
    try:
        yield
    finally:
        live_tracker.load_cameras = original


def load_graph(path: Path, want_sha: str) -> dict:
    """A preregistered graph, refused unless its bytes are the ones named in §7.1."""
    return json.loads(read_pinned(path, want_sha, 'G0A_GRAPH_PIN_MISMATCH'))


class PinnedPack:
    """The E8 pack behind its pinned MANIFEST: every read checks the bytes it returns."""

    def __init__(self, root: Path, manifest_sha: str):
        self.root = Path(root)
        listing = read_pinned(self.root / 'MANIFEST.sha256', manifest_sha, 'G0A_PIN_MISMATCH').decode()
        self.files = {rel.strip().lstrip('*'): want for want, rel in
                      (line.split(maxsplit=1) for line in listing.splitlines() if line.strip())}

    def read(self, rel: str) -> bytes:
        if rel not in self.files:
            raise SystemExit(f'PACK_FILE_NOT_IN_MANIFEST {rel}')
        return read_pinned(self.root / rel, self.files[rel], f'PACK_FILE_SHA_MISMATCH {rel}')

    def verify_all(self) -> int:
        for rel in self.files:
            self.read(rel)
        return len(self.files)


# ------------------------------------------------------------------------------------------------ shared definitions (§7.2)
def is_shown(tracking: dict) -> bool:
    """The display rule of ``e3_scoring.ticks_from_live``."""
    return bool(tracking.get('state') == 'TRACKING' and not tracking.get('lost_ticks') and tracking.get('est_xy') is not None
                and tracking.get('active_cam'))


def actor_under(S, actors: dict, camera: str, box, est) -> str:
    """The non-target actor under a shown box (primary hit, largest IoU) or, for a positional display, nearest within 1.5 m."""
    others = {k: a for k, a in actors.items() if k != TARGET and a.get('present')}
    if box is not None:
        hits = []
        for aid, a in others.items():
            body = (a.get('gt_boxes') or {}).get(camera)
            if body is None:
                continue
            j = S.judge_box(box, body, SIZE)
            if j['primary']:
                hits.append((-j['iou'], not j['center_in'], aid))
        return min(hits)[2] if hits else 'NONE'
    near = [(math.dist(est, a['xy']), aid) for aid, a in others.items() if math.dist(est, a['xy']) <= NEAR_M]
    return min(near)[1] if near else 'NONE'


# ------------------------------------------------------------------------------------------------ (a) wrong camera (§7.3)
def camera_adjacency(graph: dict, scene: dict) -> dict[str, set]:
    adj: dict[str, set] = defaultdict(set)
    pairs = [(t['from_camera_id'], t['to_camera_id']) for t in graph['transitions']]
    pairs += [tuple(o['cameras']) for o in scene.get('overlaps', []) if ENTRY in o['cameras'] and o['overlap_iou'] >= OVERLAP_IOU]
    for a, b in pairs:
        adj[a].add(b)
        adj[b].add(a)
    return dict(adj)


def graph_distance(adj: dict, a: str, b: str) -> int | None:
    if a == b:
        return 0
    dist, todo = {a: 0}, deque([a])
    while todo:
        x = todo.popleft()
        for y in sorted(adj.get(x, ())):
            if y not in dist:
                dist[y] = dist[x] + 1
                todo.append(y)
    return dist.get(b)


def required_speed(p0, tick0: int, p1, tick1: int, tol_m: float) -> float:
    return max(0.0, math.dist(p0, p1) - tol_m) / ((tick1 - tick0) * TICK_S)


def category_of(anchor: dict | None, entry: dict, chain_rows: list[dict], adj: dict, *, v_max: float = V_MAX,
                tol_m: float = NEAR_M, chain: bool = False) -> str:
    """First match of NO_ANCHOR, GRAPH_UNREACHABLE, TOO_FAST, POSSIBLE. ``anchor`` / ``entry`` / ``chain_rows`` are b-log rows."""
    if anchor is None:
        return 'NO_ANCHOR'
    c0, cw = anchor['tracking']['active_cam'], entry['tracking']['active_cam']
    if c0 != cw and graph_distance(adj, c0, cw) is None:
        return 'GRAPH_UNREACHABLE'
    pairs = [(anchor, entry)]
    if chain:                                       # S1: also every step of B1's own displayed track from the anchor to the entry
        track = [anchor] + [r for r in chain_rows if anchor['tick'] < r['tick'] <= entry['tick'] and is_shown(r['tracking'])]
        pairs += list(zip(track, track[1:]))
    fast = any(required_speed(a['tracking']['est_xy'], a['tick'], b['tracking']['est_xy'], b['tick'], tol_m) > v_max
               for a, b in pairs)
    return 'TOO_FAST' if fast else 'POSSIBLE'


def runs_of(rows: list[dict], classes: dict, cls: str, key=lambda r: None) -> list[list[dict]]:
    """Maximal runs of adjacent ticks with class ``cls`` and the same ``key``."""
    out: list[list[dict]] = []
    for r in rows:
        if classes.get(r['tick']) != cls:
            continue
        if out and r['tick'] == out[-1][-1]['tick'] + 1 and key(r) == key(out[-1][-1]):
            out[-1].append(r)
        else:
            out.append([r])
    return out


def wrong_camera_segments(S, rows: list[dict], classes: dict, gt: dict, adj: dict) -> list[dict]:
    segs = runs_of(rows, classes, 'WRONG_CAMERA', key=lambda r: r['tracking']['active_cam'])
    by_tick = {r['tick']: r for r in rows}
    correct = sorted(t for t, c in classes.items() if c == 'CORRECT')
    out, first_of_anchor = [], {}
    for seg in segs:
        entry = seg[0]
        before = [t for t in correct if t < entry['tick']]
        anchor = by_tick[before[-1]] if before else None
        cats = {name: category_of(anchor, entry, rows, adj, **{k: v for k, v in opt.items() if k != 'episode_first'})
                for name, opt in WC_VARIANTS.items()}
        key = anchor['tick'] if anchor else None
        cats['S4_episode_first'] = first_of_anchor.setdefault(key, cats['primary'])
        c0 = anchor['tracking']['active_cam'] if anchor else None
        tr = entry['tracking']
        dist = None if c0 is None else graph_distance(adj, c0, tr['active_cam'])
        out.append({'entry_tick': entry['tick'], 'ticks': len(seg), 'anchor_tick': key, 'anchor_camera': c0,
                    'camera': tr['active_cam'], 'categories': cats,
                    'switched': None if c0 is None else c0 != tr['active_cam'], 'graph_distance': dist,
                    'actor_at_entry': actor_under(S, gt[entry['tick']], tr['active_cam'], tr.get('box'), tr['est_xy']),
                    'anchor_age_s': None if anchor is None else seconds(entry['tick'] - key),
                    'required_speed_mps': None if anchor is None else round(required_speed(
                        anchor['tracking']['est_xy'], key, tr['est_xy'], entry['tick'], NEAR_M), 3)})
    return out


# ------------------------------------------------------------------------------------------------ (a) wrong person / false lock (§7.4)
def wrong_person_category(actor: str) -> str:
    if actor in SAME_COLOR:
        return f'SAME_COLOR_{actor}'
    if actor in OTHER_COLOR:
        return f'OTHER_{actor}'
    if actor != 'NONE':
        raise ValueError(f'UNKNOWN_ACTOR {actor}')
    return 'NONE'


def wrong_person_ticks(S, rows: list[dict], classes: dict, gt: dict) -> list[dict]:
    out = []
    for r in rows:
        if classes.get(r['tick']) == 'WRONG_PERSON':
            tr = r['tracking']
            actor = actor_under(S, gt[r['tick']], tr['active_cam'], tr.get('box'), tr['est_xy'])
            out.append({'tick': r['tick'], 'camera': tr['active_cam'], 'category': wrong_person_category(actor)})
    return out


def false_lock_origin(previous: str | None) -> str:
    if previous is None:
        return 'AT_START'
    if previous == 'CORRECT':
        return 'CARRIED'
    return 'AFTER_GAP' if previous in ('LOST', 'BLIND_OK') else 'FROM_WRONG'


def false_lock_ticks(S, rows: list[dict], classes: dict, gt: dict) -> list[dict]:
    order = sorted(classes)
    prev = {t: classes[p] for p, t in zip(order, order[1:])}
    out = []
    for run in runs_of(rows, classes, 'FALSE_LOCK'):
        origin = false_lock_origin(prev.get(run[0]['tick']))
        for r in run:
            tr, actors = r['tracking'], gt[r['tick']]
            locked = actor_under(S, actors, tr['active_cam'], tr.get('box'), tr['est_xy'])
            t = actors.get(TARGET)
            if locked == 'NONE' and t and t.get('present') and math.dist(tr['est_xy'], t['xy']) <= NEAR_M:
                locked = 'TARGET_NEAR'
            out.append({'tick': r['tick'], 'camera': tr['active_cam'], 'locked_on': locked, 'origin': origin})
    return out


# ------------------------------------------------------------------------------------------------ (b) N4 oracle (§7.5)
def correct_options(S, options: list[dict], actors: dict) -> list[str]:
    """Option keys whose shown (representative) box hits the target in a camera that sees it; best IoU first, then option order."""
    t = actors.get(TARGET)
    if not t or not t.get('present'):
        return []
    hits = []
    for i, o in enumerate(options):
        cam = o['camera_id']
        body = (t.get('gt_boxes') or {}).get(cam)
        if cam in (t.get('gt_visible') or []) and body is not None:
            j = S.judge_box(o['box'], body, SIZE)
            if j['primary']:
                hits.append((-j['iou'], i, o['key']))
    return [k for _, _, k in sorted(hits)]


def top2_keys(options: list[dict], target_color: str = 'red') -> list[str]:
    """The two most likely options by B1's own evidence: red, nearest to the T-1 estimate (no distance: highest score, last)."""
    red = [(i, o) for i, o in enumerate(options) if target_color in o.get('colors', [])]
    rank = sorted(red, key=lambda x: ((0, x[1]['distance_m'], x[0]) if x[1].get('distance_m') is not None
                                      else (1, -x[1]['score'], x[0])))
    return [o['key'] for _, o in rank[:2]]


def oracle_answer(target_visible: bool, display: str, correct: list[str], allowed: set) -> dict:
    """§7.5 rules in order. ``display`` = 'CORRECT' | 'WRONG' | 'NONE' (B1 output at this tick)."""
    def a(answer, option=None):
        return {'answer': answer, 'option': option}
    if not target_visible:
        return a('NOT_VISIBLE')
    if display == 'CORRECT':
        return a('KEEP')
    pick = next((k for k in correct if k in allowed), None)
    if pick is not None:
        return a('SELECT', pick)
    return a('NOT_VISIBLE') if display == 'WRONG' else a('KEEP')


def display_state(S, gt_row: dict, tick: int, tracking: dict, out: dict) -> str:
    """Score what B1 would show at this tick with the scorer's own rule."""
    if not is_shown(tracking):
        return 'NONE'
    shown = H.b1_display(tracking, out)
    box = None if shown is None else list(out[shown['camera_id']][int(shown['detection_id'][1:]) - 1]['bbox'])
    row = {'tick': tick, 'tracking': {**tracking, 'box': box}}
    ticks = S.ticks_from_live([gt_row], [row], TARGET, tick_us=TICK_US, size=SIZE)
    return 'CORRECT' if S.classify(ticks[0]) == 'CORRECT' else 'WRONG'


class OracleDecider(H.E8HandoffDecider):
    """The E8 hand-off decider (same triggers, same application, zero latency) whose answers come from Ground Truth."""

    def __init__(self, S, gt_rows: dict, *, mode: str, only_trigger: str | None = None, **kw):
        if mode not in ('perfect', 'top2'):
            raise ValueError('BAD_ORACLE_MODE')
        super().__init__(self._oracle, level='L2', scene=None, scene_sha256=None, latency='ZERO_LATENCY', **kw)
        self.S, self.gt_rows, self.mode, self.only = S, gt_rows, mode, only_trigger
        self.diag = Counter()
        self._now = None

    def trigger(self, tick, tracking):
        if self.only == 'AMBIGUOUS':                # the AMBIGUOUS condition alone (a SWITCH event must not take its tick)
            kind = super().trigger(tick, {**tracking, 'events': []})
            return kind if kind == 'AMBIGUOUS' else None
        return super().trigger(tick, tracking)

    def _ask(self, kind, tick, t_s, tracker, tracking, out):
        self._now = (tick, tracking, out)
        super()._ask(kind, tick, t_s, tracker, tracking, out)

    def _oracle(self, req):
        tick, tracking, out = self._now
        row = self.gt_rows[tick]
        actors = {a['id']: a for a in row['actors']}
        t = actors.get(TARGET)
        visible = bool(t and t.get('present') and t.get('gt_visible'))
        state = display_state(self.S, row, tick, tracking, out)
        correct = correct_options(self.S, req['options'], actors)
        allowed = {o['key'] for o in req['options']} if self.mode == 'perfect' else set(top2_keys(req['options']))
        if visible and not correct:
            self.diag['visible_without_correct_option'] += 1
            by_id = {(c['camera_id'], c['detection_id']): c for c in self.cands_by_tick.get(tick, [])}
            members = [dict(by_id[tuple(m)], key=str(i)) for i, m in enumerate(
                m for o in req['options'] for m in o['members']) if tuple(m) in by_id]
            if correct_options(self.S, members, actors):
                self.diag['correct_member_hidden_by_merge'] += 1
        if visible and correct and not set(correct) & allowed:
            self.diag['correct_option_outside_allowed'] += 1
        self.diag[f'display_{state}'] += 1
        answer = oracle_answer(visible, state, correct, allowed)
        if answer['answer'] == 'NOT_VISIBLE':      # rule 1 (target unseen) and rule 4 (wrong box, nothing to point at) apart
            self.diag['not_visible_wrong_display' if visible else 'not_visible_target_unseen'] += 1
        return answer, None, 0.0


# ------------------------------------------------------------------------------------------------ inputs
def original_pins() -> dict:
    """case_id -> SHA-256 of the pinned original GT sidecar, from the repo's frozen catalogs."""
    out = {}
    for rel in GT_PIN_FILES:
        doc = json.loads((ROOT / rel).read_text())
        out.update({c['case_id']: c['gt_sha256'] for c in doc.get('cases') or doc.get('formal_cases')})
    return out


def gt_source_of(cid: str, path: Path, raw: bytes, doc: dict, pins: dict) -> str:
    """'original' (bytes equal the pin) or 'rebuilt' (declared in provenance and listed in its folder's SHA256SUMS); else stop."""
    digest = hashlib.sha256(raw).hexdigest()
    if (doc.get('provenance') or {}).get('kind') == REBUILT_KIND:
        sums = path.parent.parent / 'SHA256SUMS'
        if not sums.is_file() or f'{digest}  gt-boxes/{path.name}' not in sums.read_text().splitlines():
            raise SystemExit(f'GT_REBUILT_NOT_IN_SHA256SUMS {cid}')
        return 'rebuilt'
    if pins.get(cid) != digest:
        raise SystemExit(f'GT_ORIGINAL_PIN_MISMATCH {cid}')
    return 'original'


def check_gt_set(inp: dict) -> str:
    """'original' = the E8 r1 pinned list; 'rebuilt' = exactly the approved §7.7 set (every E3 case rebuilt, every E6 case original,
    contents equal to the reviewed list). A matching folder checksum or B1 score is not enough: other GT can leave both unchanged."""
    if inp['gt_list_sha256'] == GT_LIST_SHA:
        return 'original'
    rebuilt = {c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt'}
    e3 = {c for c, m in inp['cases'].items() if m['dataset_group'] == 'e3'}
    if inp['gt_list_sha256'] != REBUILT_GT_LIST_SHA or rebuilt != e3:
        raise SystemExit(f"GT_SET_NOT_APPROVED list sha256 {inp['gt_list_sha256']} rebuilt {sorted(rebuilt)}")
    return 'rebuilt'


def check_tick_coverage(inp: dict) -> None:
    """The scorer silently skips a tick without a GT row, so every B1 and detection tick must have exactly one, with the target."""
    for cid in sorted(inp['cases']):
        ticks = [t['tick'] for t in inp['gt'][cid]['ticks']]
        have = {t['tick'] for t in inp['gt'][cid]['ticks'] if any(a['id'] == TARGET for a in t['actors'])}
        need = {r['tick'] for r in inp['b1'][cid]} | {r['tick'] for r in inp['ticks'][cid]}
        if len(ticks) != len(set(ticks)) or not need <= have:
            raise SystemExit(f'GT_TICKS_DO_NOT_COVER {cid}')


def f4_case_differences(per_case: dict, report: dict) -> tuple[int, list]:
    """Gate G0d (§7.7): B1 per case against the frozen F4 E3 report. Returns (cases compared, differing cases)."""
    compared, bad = 0, []
    for cid, row in sorted(per_case.items()):
        frozen = report['per_case'].get(f'{cid}|B1')
        if frozen is None:
            continue
        p = frozen['primary']
        compared += 1
        mine = (row['wrong_person_s'], round(row['follow_rate'] * row['visible_ticks']), row['visible_ticks'], row['lost_s'],
                row['false_lock_s'])
        want = (round(p['wp_s'], 1), round(p['correct']), round(p['visible']), round(p['lost_s'], 1), round(p['false_lock_s'], 1))
        if mine != want:
            bad.append({'case_id': cid, 'got': mine, 'frozen': want})
    return compared, bad


def load_inputs(pack: PinnedPack, idx: dict, gt_dirs: list[Path]) -> dict:
    cases = json.loads(pack.read('part2/cases.json'))
    gt, gt_sha, source, pins = {}, {}, {}, original_pins()
    for cid in sorted(cases):
        roots = [Path(d) for d in gt_dirs] or [Path(idx['gt_roots'][cid])]
        path = next((r / 'gt-boxes' / f'{cid}.a-log.json' for r in roots if (r / 'gt-boxes' / f'{cid}.a-log.json').is_file()), None)
        if path is None:
            raise SystemExit(f'GT_MISSING {cid}')
        raw = path.read_bytes()
        gt[cid], gt_sha[cid] = json.loads(raw), hashlib.sha256(raw).hexdigest()
        if gt[cid].get('actor_id') != TARGET:
            raise SystemExit(f'GT_TARGET_UNEXPECTED {cid}')
        source[cid] = gt_source_of(cid, path, raw, gt[cid], pins)
    listing = ''.join(f'{cid} {gt_sha[cid]}\n' for cid in sorted(gt_sha))
    def lines(rel):
        return [json.loads(x) for x in pack.read(rel).decode().splitlines() if x.strip()]
    return {'cases': cases, 'dps': idx['decision_points'], 'gt': gt, 'gt_sha256': gt_sha, 'gt_source_by_case': source,
            'gt_list_sha256': hashlib.sha256(listing.encode()).hexdigest(),
            'ticks': {c: lines(m['ticks']) for c, m in cases.items()},
            'b1': {c: json.loads(pack.read(m['b1_frozen']))['rows'] for c, m in cases.items()},
            'scene': {c: json.loads(pack.read(m['scene'])) for c, m in cases.items()},
            'cameras': json.loads(pack.read('part2/cameras.catalog.json'))['cameras']}


def regimes(inp: dict) -> dict:
    """E8 scoring convention: from the a-log, the E6 frozen value wins when present."""
    out = {}
    for d in inp['dps']:
        a = next((x for t in inp['gt'][d['case_id']]['ticks'] if t['tick'] == d['tick'] for x in t['actors'] if x['id'] == TARGET),
                 None)
        out[d['base_id']] = d.get('gt_regime_frozen') or S8.regime_from_gt(a)
    return out


# ------------------------------------------------------------------------------------------------ scoring
def score_group(S, inp: dict, rows_by_case: dict, regime_of: dict) -> dict:
    """The E8 Part-2 totals (``e8_score_run.score``) for one set of b-logs, plus per case / per family rows and tick classes."""
    per_case, classes, dp_ok = {}, {}, 0
    tot, follow_num = defaultdict(float), 0.0
    fam = defaultdict(lambda: defaultdict(float))
    for cid in sorted(inp['cases']):
        dps = [d for d in inp['dps'] if d['case_id'] == cid]
        case = {'case_id': cid, 'decision_points': [{'tick': d['tick'], 'type': d['type'], 'timestamp_us': d['tick'] * TICK_US,
                'evaluation_window_us': [d['tick'] * TICK_US, (d['tick'] + 15) * TICK_US]} for d in dps]}
        sc = F4.run_scores(S, case, inp['gt'][cid], {'rows': rows_by_case[cid]})
        pr = sc['primary']
        classes[cid] = sc['classes']
        ok = sum(V.full_track_dp_correct(regime_of[d['base_id']], window_ticks(sc['classes'], d['tick'])) for d in dps)
        row = {k: pr[k] for k in SUM_KEYS}
        row.update(follow_rate=pr['follow_rate'], dp_correct=ok, dp_n=len(dps), gt_unknown_ticks=pr['counts']['GT_UNKNOWN'])
        per_case[cid] = row
        for target in (tot, fam[inp['cases'][cid]['family']]):
            for k in SUM_KEYS + ('dp_correct', 'dp_n', 'gt_unknown_ticks'):
                target[k] += row[k] or 0
        follow_num += (pr['follow_rate'] or 0) * pr['visible_ticks']
        dp_ok += ok
    clean = lambda d: {k: (round(v, 1) if k.endswith('_s') else int(v)) for k, v in sorted(d.items())}
    total = clean(tot)
    total['follow_rate'] = round(follow_num / tot['visible_ticks'], 4) if tot['visible_ticks'] else None
    return {'totals': total, 'per_case': per_case, 'per_family': {f: clean(v) for f, v in sorted(fam.items())},
            'classes': classes}


def tally(ticks_by_key: Counter, whole: int) -> dict:
    return {k: {'seconds': seconds(n), 'share': share(n, whole)} for k, n in sorted(ticks_by_key.items())}


def breakdown(S, inp: dict, classes: dict, graph: dict) -> dict:
    wc = {name: Counter({c: 0 for c in WC_CATEGORIES}) for name in WC_VARIANTS}
    wp = Counter({c: 0 for c in WP_CATEGORIES})
    fl_on, fl_origin, fl_cross, cross = Counter(), Counter(), Counter(), defaultdict(Counter)
    per_case, segments = {}, []
    for cid in sorted(inp['cases']):
        rows, cls = inp['b1'][cid], classes[cid]
        gt = {t['tick']: {a['id']: a for a in t['actors']} for t in inp['gt'][cid]['ticks']}
        adj = camera_adjacency(graph, inp['scene'][cid])
        segs = wrong_camera_segments(S, rows, cls, gt, adj)
        wpt = wrong_person_ticks(S, rows, cls, gt)
        flt = false_lock_ticks(S, rows, cls, gt)
        case = {'wrong_camera': Counter(), 'wrong_person': Counter(), 'false_lock': Counter()}
        for s in segs:
            n = s['ticks']
            for name in WC_VARIANTS:
                wc[name][s['categories'][name]] += n
            cat = s['categories']['primary']
            case['wrong_camera'][cat] += n
            cross['switched'][f"{cat}|{ {True: 'SWITCHED', False: 'STAYED', None: 'NO_ANCHOR'}[s['switched']]}"] += n
            gd = s['graph_distance']
            cross['adjacency'][f"{cat}|{'UNKNOWN' if gd is None else 'SAME' if gd == 0 else 'ADJACENT' if gd == 1 else 'HOPS_2+'}"] += n
            cross['actor_at_entry'][f"{cat}|{s['actor_at_entry']}"] += n
            age = s['anchor_age_s']
            cross['anchor_age'][f"{cat}|{'NONE' if age is None else '<=0.4s' if age <= 0.4 else '<=2s' if age <= 2 else '>2s'}"] += n
            segments.append({'case_id': cid, **s})
        for r in wpt:
            wp[r['category']] += 1
            case['wrong_person'][r['category']] += 1
        for r in flt:
            fl_on[r['locked_on']] += 1
            fl_origin[r['origin']] += 1
            fl_cross[f"{r['locked_on']}|{r['origin']}"] += 1
            case['false_lock'][r['locked_on']] += 1
        counts = Counter(cls.values())
        for name, got, want in (('WRONG_CAMERA', sum(s['ticks'] for s in segs), counts['WRONG_CAMERA']),
                                ('WRONG_PERSON', len(wpt), counts['WRONG_PERSON']), ('FALSE_LOCK', len(flt), counts['FALSE_LOCK'])):
            if got != want:
                raise SystemExit(f'BREAKDOWN_NOT_EXHAUSTIVE {cid} {name} {got} != {want}')
        per_case[cid] = {k: {c: seconds(n) for c, n in sorted(v.items())} for k, v in case.items()}
    n_wc, n_wp, n_fl = sum(wc['primary'].values()), sum(wp.values()), sum(fl_on.values())

    def pruned(c):
        part = c['GRAPH_UNREACHABLE'] + c['TOO_FAST']
        return {'unreachable_or_too_fast_share': share(part, n_wc), 'unreachable_or_too_fast_ticks': [part, n_wc]}
    same = wp['SAME_COLOR_A'] + wp['SAME_COLOR_B']
    return {'wrong_camera': {'seconds': seconds(n_wc), 'categories': tally(wc['primary'], n_wc), **pruned(wc['primary']),
                             'sensitivity': {name: {'categories': tally(c, n_wc), **pruned(c)}
                                             for name, c in wc.items() if name != 'primary'},
                             'crosstab_seconds': {k: {c: seconds(n) for c, n in sorted(v.items())} for k, v in sorted(cross.items())},
                             'segments': segments},
            'wrong_person': {'seconds': seconds(n_wp), 'categories': tally(wp, n_wp),
                             'same_color_share': share(same, n_wp), 'same_color_ticks': [same, n_wp]},
            'false_lock': {'seconds': seconds(n_fl), 'locked_on': tally(fl_on, n_fl), 'origin': tally(fl_origin, n_fl),
                           'locked_on_by_origin': tally(fl_cross, n_fl)},
            'per_case': per_case}


def replay_arm(S, inp: dict, graph: dict, mode: str | None, only: str | None) -> tuple[dict, dict]:
    """Closed loop over every case. ``mode`` None = B1 alone (gate G0b)."""
    rows_by_case, info = {}, {'asks': Counter(), 'answers': Counter(), 'applied': Counter(), 'diagnostics': Counter()}
    for cid, meta in sorted(inp['cases'].items()):
        rows = inp['ticks'][cid]
        dec = None
        if mode is not None:
            dec = OracleDecider(S, {t['tick']: t for t in inp['gt'][cid]['ticks']}, mode=mode, only_trigger=only, case_id=cid,
                                dataset_group=meta['dataset_group'], camera_ids=meta['cameras'],
                                cands_by_tick={r['tick']: r['cands'] for r in rows})
        with calibration(inp['cameras']):
            res = H.run_case(rows, meta['cameras'], NO_CATALOG_FILE, graph, inp['scene'][cid], dec)
        rows_by_case[cid] = res['rows']
        if dec is not None:
            info['diagnostics'].update(dec.diag)
            for e in res['log']:
                info['asks'][e['trigger']] += 1
                info['answers'][e['answer']] += 1
                info['applied'][e['applied']] += 1
    return rows_by_case, {k: dict(sorted(v.items())) for k, v in info.items()}


def gain(S, inp: dict, arm: dict, b1: dict) -> dict:
    keys = ('follow_rate', 'wrong_person_s', 'wrong_camera_s', 'lost_s', 'false_lock_s', 'dp_correct')
    delta = {k: round(arm['totals'][k] - b1['totals'][k], 4) for k in keys}
    clusters = defaultdict(list)
    for cid, meta in inp['cases'].items():
        clusters[meta['family']].append((arm['per_case'][cid]['wrong_person_s'], b1['per_case'][cid]['wrong_person_s']))

    def reduction(vs):
        base = sum(b for v in vs for _, b in v)
        return 1 - sum(a for v in vs for a, _ in v) / base if base else None
    point = reduction(list(clusters.values()))
    ci = S.cluster_bootstrap({k: sorted(v) for k, v in clusters.items()}, reduction)
    ticks = [round(g['totals']['wrong_person_s'] / TICK_S) for g in (arm, b1)]
    return {'delta_vs_b1': delta, 'wrong_person_reduction': None if point is None else round(point, 4), 'wrong_person_ticks': ticks,
            'wrong_person_reduction_ci95_family_bootstrap': None if ci is None else [round(x, 4) for x in ci]}


# ------------------------------------------------------------------------------------------------ verdicts (§7.6)
def ratio(part: int, whole: int) -> Fraction | None:
    return Fraction(part, whole) if whole else None


def verdicts(r, unreachable_or_fast_share, same_color_share) -> dict:
    """The three frozen thresholds on exact ratios (rounded only for output); an empty denominator is UNDEFINED."""
    def exact(v):
        return v if v is None or isinstance(v, Fraction) else Fraction(repr(v))

    def shown(v):
        return None if v is None else round(float(v), 4)

    def over(value, yes, no):
        return 'UNDEFINED' if value is None else yes if exact(value) >= Fraction(2, 5) else no
    x = exact(r)
    agent = ('UNDEFINED' if x is None else 'STOP_AGENT_LINE' if x < Fraction(3, 10) else
             'AGENT_AFTER_N1' if x <= Fraction(3, 5) else 'ADVANCE_N3_N5')
    return {'agent_line': {'r': shown(r), 'verdict': agent},
            'n1_n2': {'share': shown(unreachable_or_fast_share),
                      'verdict': over(unreachable_or_fast_share, 'PRIORITISE_N1_N2', 'NO_PRIORITY_FROM_THIS_CRITERION')},
            'n6': {'share': shown(same_color_share),
                   'verdict': over(same_color_share, 'RECOMMEND_N6', 'NOT_RECOMMENDED_BY_THIS_CRITERION')}}


def analyze(S, inp: dict, b1_graph: dict, class_graph: dict) -> dict:
    regime_of = regimes(inp)
    b1 = score_group(S, inp, inp['b1'], regime_of)
    parts = breakdown(S, inp, b1['classes'], class_graph)
    arms = {}
    for name, (mode, only) in ARMS.items():
        rows, info = replay_arm(S, inp, b1_graph, mode, only)
        scored = score_group(S, inp, rows, regime_of)
        arms[name] = {**{k: scored[k] for k in ('totals', 'per_case', 'per_family')}, **gain(S, inp, scored, b1), **info}
    arm_ticks, b1_ticks = arms['ORACLE_PERFECT']['wrong_person_ticks']
    v = verdicts(ratio(b1_ticks - arm_ticks, b1_ticks), ratio(*parts['wrong_camera']['unreachable_or_too_fast_ticks']),
                 ratio(*parts['wrong_person']['same_color_ticks']))
    flips = {name: verdicts(None, ratio(*d['unreachable_or_too_fast_ticks']), None)['n1_n2']['verdict'] != v['n1_n2']['verdict']
             for name, d in parts['wrong_camera']['sensitivity'].items()}
    v['n1_n2']['sensitivity_changes_verdict'] = flips
    return {'b1': {k: b1[k] for k in ('totals', 'per_case', 'per_family')}, 'breakdown': parts, 'arms': arms, 'verdicts': v}


def dump(path: Path, doc) -> None:
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, allow_nan=False, ensure_ascii=False) + '\n')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pack', type=Path, required=True, help='e8-pack-20261128/pack')
    ap.add_argument('--mac-index', type=Path, required=True)
    ap.add_argument('--gt-dir', type=Path, action='append', default=[],
                    help='root(s) holding gt-boxes/<case>.a-log.json; default = the roots recorded in the Mac index')
    ap.add_argument('--allow-rebuilt-gt', action='store_true',
                    help='the recorded §7.7 decision: accept GT files rebuilt by e3_gt_rebuild.mjs (needs --f4-report, gate G0d)')
    ap.add_argument('--f4-report', type=Path, help='local/evidence/f4-658-20261122/report.json (required with rebuilt GT)')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args(argv)
    code = {p: sha_file(ROOT / p) for p in CODE_FILES}               # before anything is computed; checked again before writing
    b1_graph, class_graph = load_graph(B1_GRAPH, B1_GRAPH_SHA), load_graph(CLASS_GRAPH, CLASS_GRAPH_SHA)
    idx = json.loads(read_pinned(a.mac_index, MAC_INDEX_SHA, 'G0A_PIN_MISMATCH'))
    pack = PinnedPack(a.pack, PACK_MANIFEST_SHA)
    n_files = pack.verify_all()
    S = load_scorer()
    inp = load_inputs(pack, idx, a.gt_dir)
    gt_set = check_gt_set(inp)
    check_tick_coverage(inp)
    pinned = gt_set == 'original'
    rebuilt = sorted(c for c, s in inp['gt_source_by_case'].items() if s == 'rebuilt')
    if rebuilt and not (a.allow_rebuilt_gt and a.f4_report):
        raise SystemExit(f'GT_REBUILT_NEEDS_DECISION_AND_F4_REPORT {rebuilt}')
    rows, _ = replay_arm(S, inp, b1_graph, None, None)
    gate_b = {cid: H.b1_reproduced(rows[cid], inp['b1'][cid]) for cid in sorted(inp['cases'])}
    failed = [c for c, r in gate_b.items() if not r['ok']]
    if failed:
        raise SystemExit(f'G0B_B1_NOT_REPRODUCED {failed}')
    scored = score_group(S, inp, inp['b1'], regimes(inp))
    got = {k: scored['totals'][k] for k in E8_B1}
    if got != E8_B1:
        raise SystemExit(f'G0C_B1_TOTALS_DIFFER {got} != {E8_B1}')
    g0d = None
    if rebuilt:
        report = json.loads(read_pinned(a.f4_report, F4_REPORT_SHA, 'G0D_F4_REPORT_PIN_MISMATCH'))
        compared, bad = f4_case_differences(scored['per_case'], report)
        if bad or compared != len(rebuilt):
            raise SystemExit(f'G0D_E3_CASES_DIFFER compared {compared} of {len(rebuilt)}: {bad}')
        g0d = {'f4_report_sha256': F4_REPORT_SHA, 'rebuilt_cases_identical': compared}
    res = analyze(S, inp, b1_graph, class_graph)
    meta = {'schema': SCHEMA, 'identity': 'UNCONFIRMED', 'exploratory': True,
            'gates': {'G0a_pack_files_verified': n_files, 'G0b_b1_reproduced_cases': len(gate_b) - len(failed),
                      'G0c_b1_totals': got, 'G0d_f4_per_case': g0d},
            'inputs': {'pack_manifest_sha256': PACK_MANIFEST_SHA, 'mac_index_sha256': MAC_INDEX_SHA,
                       'gt_source': gt_set, 'gt_source_by_case': inp['gt_source_by_case'],
                       'gt_pinned_to_e8_r1': pinned, 'gt_list_sha256': inp['gt_list_sha256'], 'gt_sha256': inp['gt_sha256'],
                       'scorer_sha256': F4.SCORER_SHA, 'b1_graph_sha256': B1_GRAPH_SHA, 'class_graph_sha256': CLASS_GRAPH_SHA},
            'code_sha256': code,
            'parameters': {'v_max_mps': V_MAX, 'tolerance_m': NEAR_M, 'overlap_iou': OVERLAP_IOU, 'tick_s': TICK_S}}
    if code != {p: sha_file(ROOT / p) for p in CODE_FILES}:
        raise SystemExit('CODE_CHANGED_DURING_RUN')
    a.out.mkdir(parents=True, exist_ok=True)
    segments = res['breakdown']['wrong_camera'].pop('segments')
    dump(a.out / 'breakdown.json', {**meta, 'b1': res['b1'], 'breakdown': res['breakdown'], 'verdicts': res['verdicts']})
    dump(a.out / 'wrong_camera_segments.json', {'schema': SCHEMA, 'segments': segments})
    dump(a.out / 'oracle.json', {**meta, 'b1_totals': res['b1']['totals'], 'arms': res['arms'], 'verdicts': res['verdicts']})
    print(json.dumps({'b1': res['b1']['totals'], 'oracle': {k: v['totals'] for k, v in res['arms'].items()},
                      'verdicts': res['verdicts']}, indent=1, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
