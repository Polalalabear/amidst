"""E8 Vega visual patrol (#811; decision docs/operations/E8_VEGA_VISUAL_PATROL_DECISION_20261129.md). INFERENCE SIDE.

Runs on Colab (real RT-DETR + Vega) and in the Mac SMOKE (mock Vega). It never reads Ground Truth, renderer trajectories,
visibility or depth, and never sees HSV colour labels, rule recommendations, cross-camera merges or Baseline output: the model input
is the round's raw RT-DETR person boxes (camera, bbox, score, ground position), the source RGB, the fixed reference crop of the
tick-0 start box and the camera adjacency. Identity stays ``UNCONFIRMED``.

One round = one decision: "which candidate box of this round best shows the target of the reference image, or NOT_VISIBLE".
Vega's image path replaces the state text with the picture (vegaml docs, "Images"), so the round's candidate data and Vega's own
last valid decision ride in the question's ``instructions`` and ``criteria`` text, and the picture is one mosaic: reference crop,
every camera's thumbnail with the candidate IDs drawn on the boxes, and one numbered crop per candidate.

Replays (all clock-triggered; the next round uses Vega's own history):
- ``quality_replay``: 1 Hz on the frozen 5 Hz detections (tick 5, 10, ...), zero-latency sampling, 60 s wall timeout.
- ``period_replay``: candidate period from the measured warm end-to-end p95 (0.2 s grid, rounded up), at most one request in
  flight, the newest frame kept while busy (skipped rounds counted), stale replies (> 2 periods after their frame) not applied.
- ``measured_round``: the real pipeline (frame read, wait for the last camera, decode, RT-DETR, candidates, mosaic, Vega,
  validation, apply) timed with a monotonic clock.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

SCHEMA_REQUEST = 'e8_vega_request_v2'   # r2: question first, per-candidate facts in the options (decision doc, deviation record)
SCHEMA_RECORD = 'e8_vega_record_v2'
TICK_S = 0.2                      # r004 5 Hz source clock
TICK_US = 200_000
PATROL_STRIDE = 5                 # 1 Hz quality replay on the 5 Hz source
DIAG_POINT = ('E3-C2', 78)        # independent diagnostic (decision doc §Colab); answer not written back
NOT_VISIBLE = 'NOT_VISIBLE'
QUESTION = 'target'
MIN_SCORE = 0.15                  # e3_f4_run.CONFIG: the frozen person-detection thresholds
CAMERA_MIN_SCORES = {'CAM_ENTRY': 0.05}
FRAME_SIZE = (320, 180)
WALL_TIMEOUT_S = 60.0
STALE_PERIODS = 2
PERIOD_GRID_S = 0.2
LATENCY_BUDGET_1HZ_S = 1.0
WARMUP_ROUNDS = 3
# vegaml 0.20.1 build_prompt(opt_max_tokens=32, ins_max_tokens=256): instructions are silently cut to their first 256 reader
# tokens and every option text to 32; decide_image passes neither, so the request must fit. r1 overflowed in all 129 rounds.
INS_MAX_TOKENS = 256
OPT_MAX_TOKENS = 32
INS_TOKEN_BUDGET = 200            # conservative local estimate (estimate_tokens) must stay under this
OPT_TOKEN_BUDGET = 24
_TOKEN_RE = re.compile(r'\d|[A-Za-z]+|[^\sA-Za-z\d]')

STATUSES = ('OK', 'NOT_VISIBLE', 'ABSTAIN', 'INVALID_ID', 'ERROR', 'EXPIRED')
FAIL_STATUSES = ('ABSTAIN', 'INVALID_ID', 'ERROR', 'EXPIRED')
CANDIDATE_KEYS = ('id', 'camera_id', 'box', 'score', 'ground_xy')
# rule-side or colour-side key names that must never reach the model (HSV labels, qualification hints, rule ranking, merges, Baseline)
FORBIDDEN_INPUT_KEY = re.compile(r'(?i)(colou?r|hsv|qualif|recommend|rank|merge|member|rule|b1|hint|advice|tracking)')

# mosaic geometry (pixels)
MOSAIC_W = 1280
THUMB = FRAME_SIZE
THUMB_COLS = 4
CROP = (64, 128)
CELL = (72, 150)
REF = (96, 192)
CROP_X0 = 120
CROP_COLS = (MOSAIC_W - CROP_X0) // CELL[0]          # 16
BOX_RGB = (255, 230, 0)


# ----------------------------------------------------------------------------------------------------------- input checks
def assert_clean_input(obj: Any, where: str = 'request') -> None:
    """Refuse GT/scoring-side keys (``arms.reject_forbidden``, D385 field list) and rule/colour keys anywhere in a model input."""
    from amidst.evaluation.e7_scoring_bridge import _scan_forbidden_gt_fields
    from amidst.live_mode.aopen.arms import reject_forbidden

    def options_as_pairs(o):
        # a choice question's option names are data (the decision doc's NOT_VISIBLE option would trip the 'visib' key rule);
        # they are still scanned, as text
        if isinstance(o, dict):
            return {k: ([[ok, options_as_pairs(ov)] for ok, ov in v.items()] if k == 'criteria' and isinstance(v, dict)
                        else options_as_pairs(v)) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [options_as_pairs(v) for v in o]
        return o
    obj = options_as_pairs(obj)
    reject_forbidden(obj, where)
    _scan_forbidden_gt_fields(obj, where)

    def walk(o, w):
        if isinstance(o, dict):
            for k, v in o.items():
                if FORBIDDEN_INPUT_KEY.search(str(k)):
                    raise ValueError(f'FORBIDDEN_INPUT_KEY:{w}.{k}')
                walk(v, f'{w}.{k}')
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o):
                walk(v, f'{w}[{i}]')
    walk(obj, where)


def candidates_from_detections(dets: dict[str, list[dict]], order: list[str], ground: Callable | None = None, *,
                               min_score: float = MIN_SCORE, camera_min: dict | None = None,
                               size: tuple = FRAME_SIZE) -> list[dict]:
    """Every person box that passes the frozen threshold gets a round-unique ID (P01, P02, ... in camera order, then detector
    order). Only bbox and score are read from a detection: HSV fields of the frozen index never pass. ``ground(cam, u, v, w, h)``
    is ``tracker.Projector.ground`` on the raw box bottom centre (the point Baseline projects); None when unavailable."""
    camera_min = CAMERA_MIN_SCORES if camera_min is None else camera_min
    out = []
    for cam in order:
        for d in dets.get(cam) or []:
            score = float(d['score'])
            if score < camera_min.get(cam, min_score):
                continue
            b = [float(v) for v in d['bbox']]
            xy = ground(cam, (b[0] + b[2]) / 2, b[3], *size) if ground is not None else None
            out.append({'id': f'P{len(out) + 1:02d}', 'camera_id': cam, 'box': b, 'score': round(score, 4),
                        'ground_xy': [round(float(v), 3) for v in xy] if xy is not None else None})
    return out


def adjacency_from_graph(graph: dict, cameras: list[str]) -> dict[str, list[str]]:
    """Undirected camera adjacency of the camera graph (layout fact; no ranking, no rule state)."""
    adj = {c: set() for c in cameras}
    for e in graph.get('transitions') or []:
        a, b = e['from_camera_id'], e['to_camera_id']
        if a in adj and b in adj:
            adj[a].add(b)
            adj[b].add(a)
    return {c: sorted(v) for c, v in adj.items()}


# ----------------------------------------------------------------------------------------------------------- mosaic
def _font():
    from PIL import ImageFont
    return ImageFont.load_default()


def crop_person(img, box, size=CROP, pad: float = 0.1):
    """Aspect-preserving crop of one box (10 % padding) letterboxed into ``size``."""
    from PIL import Image
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    x0, x1 = max(0.0, x0 - pad * w), min(float(img.width), x1 + pad * w)
    y0, y1 = max(0.0, y0 - pad * h), min(float(img.height), y1 + pad * h)
    if x1 - x0 < 1 or y1 - y0 < 1:
        return Image.new('RGB', size, (96, 96, 96))
    c = img.crop((int(math.floor(x0)), int(math.floor(y0)), int(math.ceil(x1)), int(math.ceil(y1))))
    s = min(size[0] / c.width, size[1] / c.height)
    rw, rh = max(1, round(c.width * s)), max(1, round(c.height * s))
    canvas = Image.new('RGB', size, (96, 96, 96))
    canvas.paste(c.resize((rw, rh), Image.BICUBIC), ((size[0] - rw) // 2, (size[1] - rh) // 2))
    return canvas


def mosaic_size(n_cameras: int, n_candidates: int) -> tuple[int, int]:
    thumb_rows = max(1, math.ceil(n_cameras / THUMB_COLS))
    crop_rows = max(1, math.ceil(n_candidates / CROP_COLS))
    crop_h = max(REF[1] + 30, crop_rows * CELL[1] + 10)
    return MOSAIC_W, thumb_rows * THUMB[1] + crop_h


def build_mosaic(ref_img, frames: dict[str, Any], cands: list[dict], order: list[str]):
    """-> (PIL image, layout). Top: each camera's frame (native 320x180, camera name, IDs on the boxes; missing frame = grey
    MISSING). Bottom-left: REF (the fixed reference crop). Bottom: one crop per candidate with its ID underneath."""
    from PIL import Image, ImageDraw
    W, H = mosaic_size(len(order), len(cands))
    img = Image.new('RGB', (W, H), (24, 24, 24))
    draw, font = ImageDraw.Draw(img), _font()
    layout = {'size': [W, H], 'thumbs': {}, 'crops': {}, 'ref': None, 'missing_frames': []}
    by_cam: dict[str, list[dict]] = {}
    for c in cands:
        by_cam.setdefault(c['camera_id'], []).append(c)
    for i, cam in enumerate(order):
        ox, oy = (i % THUMB_COLS) * THUMB[0], (i // THUMB_COLS) * THUMB[1]
        fr = frames.get(cam)
        if fr is None:
            draw.rectangle([ox, oy, ox + THUMB[0] - 1, oy + THUMB[1] - 1], fill=(80, 80, 80))
            draw.text((ox + 120, oy + 84), 'MISSING', fill=(255, 255, 255), font=font)
            layout['missing_frames'].append(cam)
        else:
            img.paste(fr.convert('RGB').resize(THUMB, Image.BILINEAR) if fr.size != THUMB else fr.convert('RGB'), (ox, oy))
        sx = THUMB[0] / (fr.width if fr is not None else THUMB[0])
        sy = THUMB[1] / (fr.height if fr is not None else THUMB[1])
        for c in by_cam.get(cam, []):
            b = c['box']
            r = [ox + b[0] * sx, oy + b[1] * sy, ox + b[2] * sx, oy + b[3] * sy]
            draw.rectangle(r, outline=BOX_RGB, width=1)
            ty = r[1] - 11 if r[1] - 11 >= oy + 12 else r[3] + 1
            draw.rectangle([r[0], ty, r[0] + draw.textlength(c['id'], font=font) + 2, ty + 10], fill=(0, 0, 0))
            draw.text((r[0] + 1, ty), c['id'], fill=BOX_RGB, font=font)
        draw.rectangle([ox, oy, ox + draw.textlength(cam, font=font) + 4, oy + 11], fill=(0, 0, 0))
        draw.text((ox + 2, oy), cam, fill=(255, 255, 255), font=font)
        draw.rectangle([ox, oy, ox + THUMB[0] - 1, oy + THUMB[1] - 1], outline=(60, 60, 60))
        layout['thumbs'][cam] = [ox, oy, THUMB[0], THUMB[1]]
    y0 = math.ceil(len(order) / THUMB_COLS) * THUMB[1] if order else THUMB[1]
    if ref_img is not None:
        img.paste(crop_person(ref_img, (0, 0, ref_img.width, ref_img.height), REF, pad=0.0), (8, y0 + 18))
        layout['ref'] = [8, y0 + 18, REF[0], REF[1]]
    draw.text((8, y0 + 4), 'REF (target)', fill=(255, 255, 255), font=font)
    for j, c in enumerate(cands):
        cx = CROP_X0 + (j % CROP_COLS) * CELL[0]
        cy = y0 + 6 + (j // CROP_COLS) * CELL[1]
        fr = frames.get(c['camera_id'])
        crop = crop_person(fr.convert('RGB'), c['box']) if fr is not None else Image.new('RGB', CROP, (96, 96, 96))
        img.paste(crop, (cx + 4, cy + 2))
        draw.text((cx + 4, cy + CROP[1] + 4), c['id'], fill=BOX_RGB, font=font)
        layout['crops'][c['id']] = [cx + 4, cy + 2, CROP[0], CROP[1]]
    if not cands:
        draw.text((CROP_X0 + 8, y0 + 60), 'NO CANDIDATES THIS ROUND', fill=(255, 255, 255), font=font)
    return img, layout


def image_sha256(img) -> str:
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return hashlib.sha256(buf.getvalue()).hexdigest()


# ----------------------------------------------------------------------------------------------------------- state
@dataclass
class PatrolState:
    """Vega's own history: last valid box decision (INIT = the tick-0 start box), last round status, current display."""
    last_box: dict
    last_status: str = 'INIT'
    last_status_tick: int = 0
    display: dict | None = None
    counts: dict = field(default_factory=lambda: {s: 0 for s in STATUSES + ('SKIPPED',)})

    @classmethod
    def from_start(cls, start: dict) -> 'PatrolState':
        box = {'kind': 'INIT', 'camera_id': start['camera_id'], 'box': list(start['box']), 'ground_xy': start.get('ground_xy'),
               'tick': int(start.get('tick', 0))}
        return cls(last_box=box, display=dict(box))

    def snapshot(self) -> dict:
        return {'last_box': dict(self.last_box), 'last_status': self.last_status, 'last_status_tick': self.last_status_tick,
                'display': dict(self.display) if self.display else None}

    @classmethod
    def from_snapshot(cls, snap: dict) -> 'PatrolState':
        return cls(last_box=dict(snap['last_box']), last_status=snap['last_status'], last_status_tick=snap['last_status_tick'],
                   display=dict(snap['display']) if snap['display'] else None)


def _fmt_box(b) -> str:
    return '[' + ', '.join(f'{float(v):.1f}' for v in b) + ']'


def _fmt_xy(xy) -> str:
    return 'unknown' if xy is None else f'({xy[0]:.2f}, {xy[1]:.2f}) m'


def estimate_tokens(text: str) -> int:
    """Conservative reader-token estimate: one per digit and punctuation mark, words one per 6 letters (Qwen-style tokenizers
    split digits one by one). Used to keep every request under vegaml's silent limits; Colab records the reader's own count."""
    return sum(1 + (len(m) - 1) // 6 if m[0].isalpha() else 1 for m in _TOKEN_RE.findall(text))


_LAST_STATUS_TEXT = {'INIT': 'none yet', 'OK': 'a box was chosen', 'NOT_VISIBLE': 'NOT_VISIBLE (target lost)',
                     'ABSTAIN': 'you abstained', 'INVALID_ID': 'invalid answer', 'ERROR': 'no answer (error)',
                     'EXPIRED': 'answer too late (expired)', 'SKIPPED': 'round skipped (busy)'}


def _history_text(state: PatrolState, adjacency: dict[str, list[str]]) -> str:
    """Own history only. The earlier round's ID is not repeated (IDs are unique per round only); box pixels and ground are not
    spelled out (r2: the picture carries the boxes). Adjacency is given for the camera of the last valid decision only."""
    lb = state.last_box
    who = 'the start box' if lb['kind'] == 'INIT' else 'your earlier choice'
    near = ', '.join(adjacency.get(lb['camera_id']) or []) or 'none'
    return (f"Your last valid decision: {who} on {lb['camera_id']} at t={lb['tick'] * TICK_S:.1f} s. "
            f"Last round: {_LAST_STATUS_TEXT[state.last_status]}. Cameras next to {lb['camera_id']}: {near}.")


def option_text(c: dict) -> str:
    return f"person {c['id']} on {c['camera_id']}, detector score {c['score']:.2f}"


NOT_VISIBLE_TEXT = 'no candidate box shows the target'


def build_request(*, case_id: str, tick: int, cands: list[dict], cameras: list[str], adjacency: dict[str, list[str]],
                  state: PatrolState, mosaic_layout: dict, image_sha: str, purpose: str = 'patrol') -> dict:
    """One round's request. ``questions`` is the vegaml/laya ``choice`` question: options = this round's candidate IDs plus
    NOT_VISIBLE. r2 layout (decision doc, deviation record): the question comes first; each option carries its candidate's camera
    and detector score; the short instructions add the picture legend and the own history. Both stay under vegaml's silent
    token limits (``INS_TOKEN_BUDGET`` / ``OPT_TOKEN_BUDGET`` on the conservative estimate) or the request is refused."""
    for c in cands:
        if set(c) != set(CANDIDATE_KEYS):
            raise ValueError(f'CANDIDATE_KEYS {sorted(c)}')
    ids = [c['id'] for c in cands]
    if len(ids) != len(set(ids)) or NOT_VISIBLE in ids:
        raise ValueError('CANDIDATE_ID_NOT_UNIQUE')
    instructions = (
        'Question: which candidate box shows the target, the person in the reference crop REF? '
        'Answer NOT_VISIBLE if no candidate box shows the target. '
        'Picture: top, the current frame of each camera, every candidate box labelled with its ID; bottom left, REF; '
        f'bottom, one crop per candidate with its ID. Now t={tick * TICK_S:.1f} s, {len(cands)} candidate boxes. '
        + _history_text(state, adjacency))
    criteria = {c['id']: option_text(c) for c in cands}
    criteria[NOT_VISIBLE] = NOT_VISIBLE_TEXT
    if estimate_tokens(instructions) > INS_TOKEN_BUDGET:
        raise ValueError(f'INSTRUCTIONS_TOO_LONG {estimate_tokens(instructions)} > {INS_TOKEN_BUDGET}')
    if any(estimate_tokens(v) > OPT_TOKEN_BUDGET for v in criteria.values()):
        raise ValueError('OPTION_TOO_LONG')
    req = {'schema_version': SCHEMA_REQUEST, 'request_id': f'{case_id}|t{tick:06d}|{purpose}', 'case_id': case_id, 'tick': tick,
           'source_t_s': round(tick * TICK_S, 3), 'purpose': purpose, 'cameras': list(cameras), 'candidates': [dict(c) for c in cands],
           'history': state.snapshot()['last_box'], 'last_status': state.last_status,
           'questions': {QUESTION: {'type': 'choice', 'instructions': instructions, 'criteria': criteria}},
           'option_order': list(criteria),        # dumps() sorts keys on disk; this keeps the order sent
           'mosaic': {'sha256': image_sha, 'size': mosaic_layout['size'], 'missing_frames': mosaic_layout['missing_frames']},
           'identity': 'UNCONFIRMED'}
    assert_clean_input(req, req['request_id'])
    return req


# ----------------------------------------------------------------------------------------------------------- reply
def _jsonable(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (str, int, bool)) or o is None:
        return o
    try:
        f = float(o)
        return f if math.isfinite(f) else str(f)
    except (TypeError, ValueError):
        return str(o)


def parse_reply(out: Any, request: dict) -> dict:
    """Vega answer -> {status, choice, raw}. Valid: one of this round's IDs (OK) or NOT_VISIBLE. ``abstain`` is the engine's own
    refusal (ABSTAIN, not applied). Anything else: INVALID_ID; a malformed reply: ERROR."""
    ids = {c['id'] for c in request['candidates']}
    try:
        ans = out['answers'][QUESTION]
    except (KeyError, TypeError):
        return {'status': 'ERROR', 'choice': None, 'error': 'MALFORMED_REPLY', 'raw': _jsonable(out)}
    # the whole answer verbatim (vegaml: probs, confidence, prediction_set, abstain, unbound, settle_steps, energy, choice, readout)
    # plus the reply's top-level fields (n_tokens, latency_ms, mode, views, and the notebook's reader token counts)
    raw = _jsonable(ans) if isinstance(ans, dict) else {'answer': _jsonable(ans)}
    top = {k: _jsonable(v) for k, v in out.items() if k != 'answers'} if isinstance(out, dict) else {}
    if top:
        raw = {**raw, 'reply_top': top}
    choice = ans.get('choice')
    if ans.get('abstain'):
        return {'status': 'ABSTAIN', 'choice': choice, 'raw': raw}
    if choice == NOT_VISIBLE:
        return {'status': 'NOT_VISIBLE', 'choice': NOT_VISIBLE, 'raw': raw}
    if choice in ids:
        return {'status': 'OK', 'choice': choice, 'raw': raw}
    return {'status': 'INVALID_ID', 'choice': choice, 'raw': raw}


def apply_reply(state: PatrolState, parsed: dict, request: dict, apply_tick: int, *, expired: bool = False) -> dict:
    """Update display and history. OK -> show that box; NOT_VISIBLE -> show nothing; ABSTAIN / INVALID_ID / ERROR / EXPIRED -> keep
    the previous display and last valid decision (counted apart). Returns the applied display (None = nothing shown)."""
    status = 'EXPIRED' if expired else parsed['status']
    state.counts[status] += 1
    state.last_status, state.last_status_tick = status, request['tick']
    if status == 'OK':
        c = next(c for c in request['candidates'] if c['id'] == parsed['choice'])
        box = {'kind': 'SELECT', 'id': c['id'], 'camera_id': c['camera_id'], 'box': list(c['box']), 'ground_xy': c['ground_xy'],
               'tick': request['tick'], 'request_id': request['request_id'], 'applied_tick': apply_tick}
        state.last_box = box
        state.display = dict(box)
    elif status == 'NOT_VISIBLE':
        state.display = None
    return dict(state.display) if state.display else None


def blog_row(tick: int, display: dict | None, *, source: str = 'VEGA') -> dict:
    """e3-f4.b-log.v1 row for the Mac scorer (``e3_scoring.ticks_from_live``). The box is the raw detection bbox of the frame the
    decision was made on; est_xy is its ground point (``UNKNOWN_NO_GROUND`` when the projection is unavailable: the scorer then
    judges the box)."""
    if display is None:
        tr = {'state': 'LOST', 'active_cam': None, 'box': None, 'est_xy': None, 'lost_ticks': 1}
    else:
        tr = {'state': 'TRACKING', 'active_cam': display['camera_id'], 'box': list(display['box']),
              'est_xy': display.get('ground_xy') or 'UNKNOWN_NO_GROUND', 'lost_ticks': 0}
    return {'tick': tick, 'tracking': tr, 'decision_source': source, 'events': []}


# ----------------------------------------------------------------------------------------------------------- one call
def ask_once(ask: Callable, request: dict, image, *, clock: Callable = time.perf_counter, wall: Callable = time.time,
             timeout_s: float = WALL_TIMEOUT_S) -> tuple[dict, dict]:
    """Send one request; -> (parsed, timestamps). Timestamps: request (monotonic + UTC epoch), reply, validate."""
    q = request['questions']
    t_req, w_req = clock(), wall()
    try:
        out = ask(image, q)
        err = None
    except Exception as exc:          # the model failed: recorded as ERROR, the patrol goes on
        out, err = None, f'{type(exc).__name__}: {exc}'[:300]
    t_rep = clock()
    parsed = parse_reply(out, request) if err is None else {'status': 'ERROR', 'choice': None, 'error': err, 'raw': None}
    if err is None and t_rep - t_req > timeout_s:
        parsed = {**parsed, 'status': 'ERROR', 'error': f'WALL_TIMEOUT>{timeout_s}s'}
    t_val = clock()
    return parsed, {'request_mono': t_req, 'request_epoch': w_req, 'reply_mono': t_rep, 'validate_mono': t_val,
                    'vega_s': t_rep - t_req, 'validate_s': t_val - t_rep}


def _record(request: dict, parsed: dict, ts: dict, *, apply_tick: int, applied: dict | None, expired: bool, extra: dict) -> dict:
    rec = {'schema_version': SCHEMA_RECORD, 'request_id': request['request_id'], 'case_id': request['case_id'],
           'tick': request['tick'], 'purpose': request['purpose'], 'source_t_s': request['source_t_s'],
           'status': 'EXPIRED' if expired else parsed['status'], 'reply_status': parsed['status'], 'choice': parsed.get('choice'),
           'error': parsed.get('error'), 'raw': parsed.get('raw'), 'apply_tick': apply_tick,
           'apply_source_t_s': round(apply_tick * TICK_S, 3), 'applied_display': applied, 'timestamps': ts,
           'n_candidates': len(request['candidates']), 'request': request, 'identity': 'UNCONFIRMED'}
    rec.update(extra)
    return rec


# ----------------------------------------------------------------------------------------------------------- replays
def patrol_ticks(rounds: list[dict], stride: int = PATROL_STRIDE) -> list[int]:
    return [r['tick'] for r in rounds if r['tick'] > 0 and r['tick'] % stride == 0]


def _round_inputs(rnd: dict, load_frame: Callable, order: list[str]) -> tuple[dict, float]:
    t0 = time.perf_counter()
    frames = {cam: (load_frame(rel) if rel else None) for cam, rel in ((c, (rnd.get('frames') or {}).get(c)) for c in order)}
    return frames, time.perf_counter() - t0


def quality_replay(case: dict, rounds: list[dict], ask: Callable, load_frame: Callable, ref_img, *, stride: int = PATROL_STRIDE,
                   diag_tick: int | None = None, save_mosaic: Callable | None = None, clock: Callable = time.perf_counter,
                   wall: Callable = time.time, on_record: Callable[[list[dict]], None] | None = None,
                   order_probe: bool = False) -> dict:
    """1 Hz zero-latency quality replay of one case on the frozen detections. ``case``: {case_id, cameras, adjacency, start}.
    Returns {'records', 'rows' (tick 0 + every decision tick), 'diag' (record or None), 'counts'}. The diagnostic request uses the
    history as it stood before ``diag_tick`` and is never applied. ``on_record(records so far)`` runs after every round (the
    notebook's first-10 check raises there to stop the run). ``order_probe``: every patrol round with 2+ candidates is asked once
    more with the options reversed (diagnostic, not applied, not timed)."""
    cid, order = case['case_id'], case['cameras']
    by_tick = {r['tick']: r for r in rounds}
    state = PatrolState.from_start(case['start'])
    rows, records, diag = [blog_row(0, state.display)], [], None
    for tick in patrol_ticks(rounds, stride):
        if diag_tick is not None and diag is None and tick > diag_tick:
            diag = _diag(case, by_tick[diag_tick], state, ask, load_frame, ref_img, save_mosaic, clock, wall)
        rec = _one_round(case, by_tick[tick], state, ask, load_frame, ref_img, save_mosaic, clock, wall, purpose='patrol',
                         probe=order_probe)
        records.append(rec)
        rows.append(blog_row(tick, state.display))
        if on_record is not None:
            on_record(records)
    if diag_tick is not None and diag is None:
        diag = _diag(case, by_tick[diag_tick], state, ask, load_frame, ref_img, save_mosaic, clock, wall)
    return {'case_id': cid, 'records': records, 'rows': rows, 'diag': diag, 'counts': dict(state.counts)}


def _prepare(case, rnd, state, load_frame, ref_img, save_mosaic, purpose, clock):
    order = case['cameras']
    t0 = clock()
    frames, _ = _round_inputs(rnd, load_frame, order)
    t1 = clock()
    img, layout = build_mosaic(ref_img, frames, rnd['cands'], order)
    t2 = clock()
    req = build_request(case_id=case['case_id'], tick=rnd['tick'], cands=rnd['cands'], cameras=order, adjacency=case['adjacency'],
                        state=state, mosaic_layout=layout, image_sha='PENDING', purpose=purpose)
    seg = {'frames_s': t1 - t0, 'mosaic_s': t2 - t1, 'build_s': clock() - t2}
    # bookkeeping outside the timed segments (review #812 items 2 and PNG hash): the image hash and the Drive copy
    req['mosaic']['sha256'] = image_sha256(img)
    if save_mosaic is not None:
        save_mosaic(req['request_id'], img)
    return req, img, seg


def reversed_request(req: dict) -> dict:
    """Order probe (r2, pre-declared, never applied): the same request with the candidate options in reverse order (NOT_VISIBLE
    stays last). A choice that follows the position instead of the person shows the reader is position-bound."""
    q = req['questions'][QUESTION]
    ids = [k for k in q['criteria'] if k != NOT_VISIBLE][::-1]
    crit = {k: q['criteria'][k] for k in ids + [NOT_VISIBLE]}
    return {**req, 'request_id': req['request_id'] + '|rev', 'purpose': 'order_probe', 'option_order': list(crit),
            'questions': {QUESTION: {**q, 'criteria': crit}}}


def order_probe(ask, req, img, parsed, clock=time.perf_counter, wall=time.time) -> dict | None:
    """Ask the reversed request when the round has 2+ candidates; -> {status, choice, same_choice, raw} (None otherwise)."""
    if len(req['candidates']) < 2:
        return None
    rev = reversed_request(req)
    p2, _ = ask_once(ask, rev, img, clock=clock, wall=wall)
    return {'request_id': rev['request_id'], 'option_order': rev['option_order'], 'status': p2['status'], 'choice': p2.get('choice'),
            'same_choice': p2.get('choice') == parsed.get('choice'), 'error': p2.get('error'), 'raw': p2.get('raw')}


def _one_round(case, rnd, state, ask, load_frame, ref_img, save_mosaic, clock, wall, *, purpose, probe: bool = False):
    req, img, seg = _prepare(case, rnd, state, load_frame, ref_img, save_mosaic, purpose, clock)
    parsed, ts = ask_once(ask, req, img, clock=clock, wall=wall)
    t_a = clock()
    applied = apply_reply(state, parsed, req, rnd['tick'])
    ts.update({'apply_mono': clock(), 'apply_s': clock() - t_a, **seg})
    extra = {'latency_mode': 'ZERO_LATENCY_1HZ'}
    if probe:                                  # after apply, outside the round's timestamps; the answer is never applied
        extra['order_probe'] = order_probe(ask, req, img, parsed, clock, wall)
    return _record(req, parsed, ts, apply_tick=rnd['tick'], applied=applied, expired=False, extra=extra)


def _diag(case, rnd, state, ask, load_frame, ref_img, save_mosaic, clock, wall):
    shadow = PatrolState.from_snapshot(state.snapshot())       # the patrol state is untouched
    req, img, seg = _prepare(case, rnd, shadow, load_frame, ref_img, save_mosaic, 'diag', clock)
    parsed, ts = ask_once(ask, req, img, clock=clock, wall=wall)
    ts.update(seg)
    return _record(req, parsed, ts, apply_tick=rnd['tick'], applied=None, expired=False,
                   extra={'latency_mode': 'DIAG_NOT_APPLIED', 'history_from_tick': state.last_status_tick})


def period_from_p95(p95_s: float, grid: float = PERIOD_GRID_S) -> float:
    """Candidate patrol period: warm end-to-end p95 rounded UP to the 0.2 s source grid (at least one grid step)."""
    if p95_s is None or not math.isfinite(p95_s) or p95_s < 0:
        raise ValueError('P95_INVALID')
    k = max(1, math.ceil(round(p95_s / grid, 9)))
    return round(k * grid, 3)


class Scheduler:
    """Clock-triggered rounds every ``period_ticks`` on the source clock with at most one request in flight. While busy the
    newest triggered frame is kept (an older kept frame counts as SKIP) and sent as soon as the reply lands. A reply whose age
    (apply tick - frame tick) exceeds ``stale_periods`` periods is EXPIRED. ``latency_ticks(frame_tick, issue_tick)`` returns
    the reply delay in ticks (>= 1) and may run the real model; ``on_event(ev)`` is called synchronously for every event, so an
    APPLY updates the patrol state before the next ISSUE builds its request."""

    def __init__(self, period_ticks: int, latency_ticks: Callable[[int, int], int], on_event: Callable[[dict], None],
                 stale_periods: int = STALE_PERIODS):
        if period_ticks < 1:
            raise ValueError('PERIOD_TICKS')
        self.p, self.lat, self.emit, self.stale = period_ticks, latency_ticks, on_event, stale_periods
        self.pending: dict | None = None
        self.kept: int | None = None

    def _issue(self, frame_tick: int, t: int) -> None:
        lat = max(1, int(self.lat(frame_tick, t)))
        self.pending = {'kind': 'ISSUE', 'tick': t, 'frame_tick': frame_tick, 'issue_tick': t, 'apply_tick': t + lat, 'latency_ticks': lat}
        self.emit(dict(self.pending))

    def step(self, t: int) -> None:
        # 1) a reply due now is applied; 2) this tick's trigger frame is registered (an older kept frame is SKIPped); 3) if
        # idle, the newest kept frame is sent. Registering before sending keeps the newest frame (review #812 item 3).
        if self.pending is not None and self.pending['apply_tick'] <= t:
            pd, self.pending = self.pending, None
            age = t - pd['frame_tick']
            self.emit({'kind': 'APPLY', 'tick': t, 'frame_tick': pd['frame_tick'], 'issue_tick': pd['issue_tick'], 'age_ticks': age,
                       'expired': age > self.stale * self.p})
        if t > 0 and t % self.p == 0:
            if self.kept is not None:
                self.emit({'kind': 'SKIP', 'tick': self.kept, 'reason': 'REPLACED_BY_NEWER_FRAME'})
            self.kept = t
        if self.pending is None and self.kept is not None:
            kept, self.kept = self.kept, None
            self._issue(kept, t)

    def finish(self, n_ticks: int) -> None:
        if self.kept is not None:
            self.emit({'kind': 'SKIP', 'tick': self.kept, 'reason': 'END_OF_CASE'})
            self.kept = None
        if self.pending is not None:
            self.emit({'kind': 'UNAPPLIED', 'tick': n_ticks, 'frame_tick': self.pending['frame_tick'],
                       'issue_tick': self.pending['issue_tick']})
            self.pending = None


def schedule(n_ticks: int, period_ticks: int, latency_ticks: Callable[[int, int], int], *,
             stale_periods: int = STALE_PERIODS) -> list[dict]:
    """Run the ``Scheduler`` over ticks 0..n_ticks-1 and return the events in order."""
    events: list[dict] = []
    sch = Scheduler(period_ticks, latency_ticks, events.append, stale_periods)
    for t in range(n_ticks):
        sch.step(t)
    sch.finish(n_ticks)
    return events


def latency_to_ticks(seconds: float) -> int:
    return max(1, math.ceil(round(seconds / TICK_S, 9)))


def period_replay(case: dict, rounds: list[dict], ask: Callable, load_frame: Callable, ref_img, *, period_s: float,
                  detector_side_s: float, save_mosaic: Callable | None = None, clock: Callable = time.perf_counter,
                  wall: Callable = time.time) -> dict:
    """Continuous replay at the measured candidate period on the frozen detections. Reply delay = ``detector_side_s`` (warm p95 of
    frame read .. candidates from the latency run) + this call's measured mosaic + Vega + validation time, rounded up to the
    0.2 s grid. The display holds between applies; one b-log row per 5 Hz tick."""
    cid, order = case['case_id'], case['cameras']
    by_tick = {r['tick']: r for r in rounds}
    n_ticks = max(by_tick) + 1
    period_ticks = latency_to_ticks(period_s)
    state = PatrolState.from_start(case['start'])
    inflight: dict[int, tuple] = {}

    def lat(frame_tick, issue_tick):
        req, img, seg = _prepare(case, by_tick[frame_tick], state, load_frame, ref_img, save_mosaic, f'period{period_ticks}', clock)
        req['issue_tick'] = issue_tick
        parsed, ts = ask_once(ask, req, img, clock=clock, wall=wall)
        model_s = seg['mosaic_s'] + seg['build_s'] + ts['vega_s'] + ts['validate_s']     # no hash, no Drive write
        ts.update(seg)
        inflight[frame_tick] = (req, parsed, ts, model_s)
        return latency_to_ticks(detector_side_s + model_s)

    events, rows, records = [], [], []

    def on_event(ev):
        events.append(ev)
        if ev['kind'] == 'APPLY':
            req, parsed, ts, model_s = inflight.pop(ev['frame_tick'])
            t_a = clock()
            applied = apply_reply(state, parsed, req, ev['tick'], expired=ev['expired'])
            ts.update({'apply_mono': clock(), 'apply_s': clock() - t_a})
            records.append(_record(req, parsed, ts, apply_tick=ev['tick'], applied=applied, expired=ev['expired'],
                                   extra={'latency_mode': 'MEASURED_PERIOD', 'period_s': period_s, 'issue_tick': ev['issue_tick'],
                                          'age_s': round(ev['age_ticks'] * TICK_S, 3), 'model_side_s': model_s,
                                          'detector_side_s': detector_side_s}))
        elif ev['kind'] == 'SKIP':
            state.counts['SKIPPED'] += 1

    sch = Scheduler(period_ticks, lat, on_event)
    for t in range(n_ticks):
        sch.step(t)
        rows.append(blog_row(t, state.display))
    sch.finish(n_ticks)
    return {'case_id': cid, 'period_s': period_s, 'period_ticks': period_ticks, 'detector_side_s': detector_side_s,
            'records': records, 'rows': rows, 'events': events, 'counts': dict(state.counts),
            'calls': sum(1 for e in events if e['kind'] == 'ISSUE'),
            'unapplied': [e for e in events if e['kind'] == 'UNAPPLIED']}


# ----------------------------------------------------------------------------------------------------------- latency run
SEGMENTS = ('grab_s', 'wait_cams_s', 'decode_s', 'detect_s', 'candidates_s', 'mosaic_s', 'queue_s', 'vega_s', 'validate_s',
            'apply_s')
DETECTOR_SIDE = ('grab_s', 'wait_cams_s', 'decode_s', 'detect_s', 'candidates_s')


def measured_round(*, case: dict, tick: int, frame_paths: dict[str, Any], read_bytes: Callable, decode: Callable, detect: Callable,
                   ground: Callable | None, ref_img, state: PatrolState, ask: Callable, clock: Callable = time.perf_counter,
                   wall: Callable = time.time, sync: Callable | None = None) -> dict:
    """The real pipeline for one full camera batch, every segment on the monotonic clock. ``detect(list[PIL]) -> (dets per image,
    timing ms)`` is ``live_mode.detector.LiveDetector.detect``; ``sync`` (e.g. torch.cuda.synchronize) runs before each stamp
    that follows GPU work. End-to-end = first frame read started -> result applied (decision doc: earliest adopted frame
    acquisition to apply). Same process, sequential: ``queue_s`` is the gap between the request being ready and being sent."""
    order = case['cameras']
    t0 = clock()
    raw, ready = {}, {}
    for cam in order:
        p = frame_paths.get(cam)
        raw[cam] = read_bytes(p) if p else None
        ready[cam] = clock()
    first, last = min(ready.values()), max(ready.values())
    t_dec0 = clock()
    images = {cam: (decode(b) if b is not None else None) for cam, b in raw.items()}
    t_dec1 = clock()
    cams_present = [c for c in order if images[c] is not None]
    dets_list, det_ms = detect([images[c] for c in cams_present]) if cams_present else ([], {})
    if sync is not None:
        sync()
    t_det = clock()
    dets = {c: d for c, d in zip(cams_present, dets_list)}
    cands = candidates_from_detections(dets, order, ground)
    t_cand = clock()
    img, layout = build_mosaic(ref_img, images, cands, order)
    req = build_request(case_id=case['case_id'], tick=tick, cands=cands, cameras=order, adjacency=case['adjacency'], state=state,
                        mosaic_layout=layout, image_sha='PENDING', purpose='latency')
    t_ready = clock()
    parsed, ts = ask_once(ask, req, img, clock=clock, wall=wall)
    t_a = clock()
    applied = apply_reply(state, parsed, req, tick)
    t_done = clock()
    seg = {'grab_s': first - t0, 'wait_cams_s': last - first, 'decode_s': t_dec1 - t_dec0, 'detect_s': t_det - t_dec1,
           'candidates_s': t_cand - t_det, 'mosaic_s': t_ready - t_cand, 'queue_s': ts['request_mono'] - t_ready,
           'vega_s': ts['vega_s'], 'validate_s': ts['validate_s'], 'apply_s': t_done - t_a}
    seg['end_to_end_s'] = t_done - t0
    seg['frames_to_boxes_s'] = t_det - first
    seg['detector_side_s'] = sum(seg[k] for k in DETECTOR_SIDE)
    req['mosaic']['sha256'] = image_sha256(img)          # after the clock: hashing is bookkeeping, not pipeline work
    rec = _record(req, parsed, {**ts, 'apply_mono': t_done, 'start_mono': t0}, apply_tick=tick, applied=applied, expired=False,
                  extra={'latency_mode': 'PIPELINE_MEASURE', 'segments': seg, 'detector_timing_ms': det_ms,
                         'n_detections_by_camera': {c: len(dets.get(c, [])) for c in order}, 'cameras_missing': [c for c in order if images[c] is None]})
    return rec


def percentile(xs: Iterable[float], q: float) -> float | None:
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def latency_summary(records: list[dict], *, warmup: int = WARMUP_ROUNDS, budget_s: float = LATENCY_BUDGET_1HZ_S) -> dict:
    """Warm p50/p95/mean/max per segment (first ``warmup`` rounds excluded, the first one reported as cold), overrun rate against
    the 1 Hz budget, the candidate period, and skipped rounds / answer age when the measured end-to-end series is scheduled at
    1 Hz and at the candidate period (one request in flight)."""
    segs = [r['segments'] for r in records]
    warm = segs[warmup:] if len(segs) > warmup else segs
    keys = SEGMENTS + ('end_to_end_s', 'frames_to_boxes_s', 'detector_side_s')
    table = {k: {'p50': percentile([s[k] for s in warm], .5), 'p95': percentile([s[k] for s in warm], .95),
                 'mean': (sum(s[k] for s in warm) / len(warm)) if warm else None, 'max': max((s[k] for s in warm), default=None)}
             for k in keys}
    e2e = [s['end_to_end_s'] for s in warm]
    p95 = table['end_to_end_s']['p95']
    out = {'n_rounds': len(segs), 'warmup_excluded': min(warmup, len(segs)), 'n_warm': len(warm), 'segments': table,
           'cold_start_round': segs[0] if segs else None, 'overrun_rate_1hz': (sum(x > budget_s for x in e2e) / len(e2e)) if e2e else None,
           'p95_le_1s': p95 is not None and p95 <= budget_s}
    if p95 is not None:
        period = period_from_p95(p95)
        out['candidate_period_s'] = period
        out['overrun_rate_candidate_period'] = sum(x > period for x in e2e) / len(e2e)
        for name, per in (('at_1hz', 1.0), ('at_candidate_period', period)):
            out[name] = simulate_series(e2e, per)
    return out


def simulate_series(e2e_s: list[float], period_s: float) -> dict:
    """Schedule a measured end-to-end series (in order, cycled) at ``period_s`` with one request in flight."""
    if not e2e_s:
        return {}
    pt = max(1, round(period_s / TICK_S))
    it = iter(range(10 ** 9))
    n = len(e2e_s)
    evs = schedule(pt * n + 1, pt, lambda f, i: latency_to_ticks(e2e_s[next(it) % n]))
    ages = [e['age_ticks'] * TICK_S for e in evs if e['kind'] == 'APPLY']
    return {'period_s': period_s, 'issued': sum(e['kind'] == 'ISSUE' for e in evs), 'skipped': sum(e['kind'] == 'SKIP' for e in evs),
            'expired': sum(1 for e in evs if e['kind'] == 'APPLY' and e['expired']),
            'answer_age_p50_s': percentile(ages, .5), 'answer_age_p95_s': percentile(ages, .95)}


def first_check(records: list[dict], n: int = 10) -> dict:
    """Decision doc: the first rounds verify data, image and option mapping. Structural failures raise (stop the run and report);
    the counts are printed and kept in RUN_NOTES."""
    head = records[:n]
    for r in head:
        req = r['request']
        ids = [c['id'] for c in req['candidates']]
        crit = list(req['questions'][QUESTION]['criteria'])
        if crit != ids + [NOT_VISIBLE]:
            raise RuntimeError(f'FIRST_CHECK_OPTIONS {r["request_id"]}')
        if r['status'] == 'OK':
            c = next(c for c in req['candidates'] if c['id'] == r['choice'])
            if (r['applied_display'] or {}).get('camera_id') != c['camera_id'] or (r['applied_display'] or {}).get('box') != c['box']:
                raise RuntimeError(f'FIRST_CHECK_MAPPING {r["request_id"]}')
    statuses = {s: sum(1 for r in head if r['status'] == s) for s in STATUSES}
    if head and statuses['ERROR'] + statuses['INVALID_ID'] == len(head):
        raise RuntimeError(f'FIRST_CHECK_NO_VALID_ANSWER {statuses}: report to the coordinator, do not change settings')
    # what reached the reader (review #812 item 1): the reader's own token counts when the notebook could load its tokenizer
    counts = [((r.get('raw') or {}).get('reply_top') or {}).get('reader_tokens') for r in head]
    known = [c for c in counts if isinstance(c, dict)]
    for r, c in zip(head, counts):
        if isinstance(c, dict) and (c.get('instructions', 0) > INS_MAX_TOKENS or c.get('option_max', 0) > OPT_MAX_TOKENS):
            raise RuntimeError(f'FIRST_CHECK_TRUNCATED {r["request_id"]} {c}: the reader would cut the question; stop and report')
    return {'n': len(head), 'statuses': statuses, 'candidates': [r['n_candidates'] for r in head],
            'missing_frames': [r['request']['mosaic']['missing_frames'] for r in head],
            'mosaic_sizes': sorted({tuple(r['request']['mosaic']['size']) for r in head}),
            'estimated_instruction_tokens': [estimate_tokens(r['request']['questions'][QUESTION]['instructions']) for r in head],
            'reader_tokens': counts if known else 'UNKNOWN',
            'n_tokens': [((r.get('raw') or {}).get('reply_top') or {}).get('n_tokens') for r in head]}


def option_order(req: dict) -> list[str]:
    """Order the options were sent in (r1 records predate ``option_order``: candidates in ID order, then NOT_VISIBLE)."""
    return req.get('option_order') or [c['id'] for c in req['candidates']] + [NOT_VISIBLE]


def order_probe_summary(records: list[dict]) -> dict:
    """Position check over the quality rounds with 2+ candidates: how often the reader picked the first option, and how often the
    reversed request kept the same person (person-bound) vs. picked the new first option (position-bound)."""
    multi = [r for r in records if r['n_candidates'] >= 2]
    first = sum(1 for r in multi if r.get('choice') == option_order(r['request'])[0])
    probes = [r['order_probe'] for r in multi if r.get('order_probe')]
    same = sum(1 for p in probes if p['same_choice'])
    rev_first = sum(1 for p in probes if p.get('choice') == p['option_order'][0])
    return {'rounds_2plus': len(multi), 'chose_first_option': first, 'probes': len(probes), 'probe_same_choice': same,
            'probe_chose_new_first_option': rev_first,
            'statuses': {s: sum(1 for r in multi if r['status'] == s) for s in STATUSES}}


def frozen_detect(rnd: dict, order: list[str]) -> Callable:
    """SMOKE stand-in for ``LiveDetector.detect``: the round's frozen boxes for the cameras that have a frame."""
    def detect(images):
        present = [c for c in order if (rnd.get('frames') or {}).get(c)]
        if len(images) != len(present):
            raise ValueError('FROZEN_DETECT_CAMERAS')
        by = {c: [] for c in present}
        for c in rnd['cands']:
            if c['camera_id'] in by:
                by[c['camera_id']].append({'bbox': list(c['box']), 'score': c['score']})
        return [by[c] for c in present], {'preprocess': 0.0, 'forward': 0.0, 'post': 0.0}
    return detect


# ----------------------------------------------------------------------------------------------------------- backends
def mock_vega(image, questions: dict) -> dict:
    """Deterministic SMOKE stand-in (no model): a hash of the question text picks an option; 1 in 10 abstains, 1 in 20 answers an
    ID that is not an option, so every status path is exercised."""
    q = questions[QUESTION]
    keys = list(q['criteria'])
    h = int(hashlib.sha256(q['instructions'].encode()).hexdigest(), 16)
    if h % 20 == 1:
        choice, abstain = 'P99', False
    else:
        choice, abstain = keys[h % len(keys)], h % 10 == 3
    probs = {k: (0.6 if k == choice else 0.4 / max(1, len(keys) - 1)) for k in keys}
    # vegaml's native answer keys (probs, confidence, ...) and top-level fields
    return {'answers': {QUESTION: {'choice': choice, 'probs': probs, 'confidence': 0.6, 'abstain': abstain, 'unbound': False,
                                   'prediction_set': [choice], 'settle_steps': 0, 'energy': 0.0}},
            'n_tokens': estimate_tokens(q['instructions']), 'latency_ms': 0.0, 'mode': 'mock', 'views': 1}


def vega_ask(model, count_tokens: Callable[[str], int] | None = None) -> Callable:
    """Real backend: ``vegaml.load()`` (default 0.8B reader); ``decide_image(image, questions)`` per the vegaml docs. With
    ``count_tokens`` (the reader's tokenizer, ``reader_token_counter``) every reply also carries ``reader_tokens`` =
    {instructions, option_max}. The count runs after ``decide_image`` but inside ``ask``, so it is included in ``ask_once``'s
    ``vega_s`` (a tokenizer pass over a few hundred characters, small next to the model call; Neon review, not re-timed so
    the r2 pin 7ffa2c2b keeps the same timing path). Comment-only change: the inference behaviour is the pinned one."""
    def ask(image, questions):
        out = model.decide_image(image, questions)
        if count_tokens is not None and isinstance(out, dict):
            q = questions[QUESTION]
            try:
                out = {**out, 'reader_tokens': {'instructions': int(count_tokens(q['instructions'])),
                                                'option_max': max(int(count_tokens(v)) for v in q['criteria'].values())}}
            except Exception as exc:               # counting is diagnostic only
                out = {**out, 'reader_tokens': f'UNKNOWN {type(exc).__name__}'}
        return out
    return ask


def reader_token_counter(model=None, repo_id: str = 'nandakishorm/vega-U') -> Callable[[str], int] | None:
    """The reader's tokenizer as text -> token count (no special tokens), from the loaded model when it exposes one, else from the
    HF repo; None when neither works (first_check then reports UNKNOWN and only the local estimate guards the limit)."""
    tok = None
    for path in (('tokenizer',), ('tok',), ('reader', 'tokenizer'), ('processor', 'tokenizer'), ('model', 'tokenizer')):
        o = model
        for a in path:
            o = getattr(o, a, None)
        if o is not None and callable(getattr(o, 'encode', None)):
            tok = o
            break
    if tok is None:
        try:
            from transformers import AutoTokenizer
            tok = AutoTokenizer.from_pretrained(repo_id)
        except Exception:
            return None

    def count(text: str) -> int:
        try:
            return len(tok.encode(text, add_special_tokens=False))
        except TypeError:
            return len(tok.encode(text))
    return count


def vega_provenance(model=None, repo_id: str = 'nandakishorm/vega-U') -> dict:
    """Package versions, the decide_image signature and the reader snapshot commit in the local HF cache (UNKNOWN if absent)."""
    import inspect
    prov: dict[str, Any] = {'reader_repo_id': repo_id}
    for name in ('vegaml', 'laya', 'torch', 'transformers'):
        try:
            prov[f'{name}_version'] = __import__(name).__version__
        except Exception:
            prov[f'{name}_version'] = 'UNKNOWN'
    try:
        prov['decide_image_signature'] = str(inspect.signature(model.decide_image)) if model is not None else 'UNKNOWN'
    except Exception:
        prov['decide_image_signature'] = 'UNKNOWN'
    try:
        from huggingface_hub import scan_cache_dir
        revs = [r.commit_hash for repo in scan_cache_dir().repos if repo.repo_id == repo_id for r in repo.revisions]
        prov['reader_snapshot_commits'] = sorted(revs) or 'UNKNOWN'
    except Exception:
        prov['reader_snapshot_commits'] = 'UNKNOWN'
    return prov


def dumps(o: Any) -> str:
    return json.dumps(_jsonable(o), sort_keys=True, ensure_ascii=False)


# ----------------------------------------------------------------------------------------------------------- run folder (Colab)
RUN_SCHEMA = 'e8_vega_run_v1'
RUN_KINDS = ('quality', 'period', 'latency')


def safe_name(request_id: str) -> str:
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', request_id)


def mosaic_saver(output_dir, kind: str, quality: int = 92) -> Callable:
    """Save every mosaic as JPEG under ``mosaics/<kind>/`` (the request records the PNG SHA-256 of the exact image sent)."""
    from pathlib import Path
    d = Path(output_dir) / 'mosaics' / kind
    d.mkdir(parents=True, exist_ok=True)

    def save(request_id, img):
        img.save(d / f'{safe_name(request_id)}.jpg', format='JPEG', quality=quality)
    return save


def result_path(output_dir, kind: str, case_id: str):
    from pathlib import Path
    return Path(output_dir) / kind / f'{case_id}.json'


def save_result(output_dir, kind: str, case_id: str, result: dict, fingerprint: dict) -> None:
    p = result_path(output_dir, kind, case_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(dumps({'schema_version': RUN_SCHEMA, 'kind': kind, 'fingerprint': fingerprint, 'result': result}) + '\n')


def load_result(output_dir, kind: str, case_id: str, fingerprint: dict) -> dict | None:
    """Resume: a finished case with the same fingerprint (pinned commit, pack MANIFEST, SMOKE flag, period) is not re-run."""
    p = result_path(output_dir, kind, case_id)
    if not p.is_file():
        return None
    doc = json.loads(p.read_text())
    return doc['result'] if doc.get('fingerprint') == _jsonable(fingerprint) else None


def package_vega_run(output_dir, run_name: str, notes: dict) -> dict:
    """quality/, period/, latency/, mosaics/ and RUN_NOTES.json -> ``<output_dir>/<run_name>.zip`` with a MANIFEST.sha256."""
    import zipfile
    from pathlib import Path
    out = Path(output_dir)
    (out / 'RUN_NOTES.json').write_text(dumps(notes) + '\n')
    files = [out / 'RUN_NOTES.json'] + sorted(p for k in RUN_KINDS + ('mosaics',) if (out / k).is_dir()
                                              for p in (out / k).rglob('*') if p.is_file())

    def sha(p):
        h = hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest()
    manifest = '\n'.join(f'{sha(p)}  {p.relative_to(out).as_posix()}' for p in files) + '\n'
    (out / 'MANIFEST.sha256').write_text(manifest)
    zpath = out / f'{run_name}.zip'
    with zipfile.ZipFile(zpath, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for p in files + [out / 'MANIFEST.sha256']:
            zf.write(p, f'{run_name}/{p.relative_to(out).as_posix()}')
    side = zpath.with_name(zpath.name + '.sha256')
    digest = sha(zpath)
    side.write_text(f'{digest}  {zpath.name}\n')
    return {'zip': str(zpath), 'zip_sha256': digest, 'files': len(files) + 1}


def load_pack(pack_root) -> dict:
    """Colab: read cases, rounds and PACK_INFO (no GT exists in the pack; every JSON is re-checked here)."""
    from pathlib import Path
    root = Path(pack_root)
    info = json.loads((root / 'PACK_INFO.json').read_text())
    cases = json.loads((root / 'cases.json').read_text())
    assert_clean_input(info, 'PACK_INFO')
    assert_clean_input(cases, 'cases.json')
    rounds = {}
    for cid, c in cases.items():
        rows = [json.loads(x) for x in (root / c['rounds']).read_text().splitlines() if x.strip()]
        for r in rows:
            assert_clean_input(r, f'rounds/{cid}')
        rounds[cid] = rows
    n = sum(len(patrol_ticks(rounds[c])) for c in cases)
    if n != info['patrol_calls_1hz']:
        raise RuntimeError(f'PATROL_COUNT {n} != {info["patrol_calls_1hz"]}')
    return {'root': root, 'info': info, 'cases': cases, 'rounds': rounds}
