"""E8b visual patrol (#834): OpenAI and Qwen2.5-VL readers on the unchanged Vega r2 setup. INFERENCE SIDE (no GT).

Pre-registration: issue #834. Everything except the reader is the Vega r2 pipeline in ``e8_vega`` (pack, 129 rounds, mosaic,
``build_request`` text, ``parse_reply`` / ``apply_reply``, order probe, replays). This module only adds ``ask`` adapters with the
``e8_vega`` contract ``ask(image, questions) -> {'answers': {'target': {...}}, ...}``:

- the same question text: ``instructions`` verbatim, then the options one per line as ``- <key>: <criteria text>``;
- one short system prompt asking for ``{"choice": "<option key>", "confidence": <0..1>}`` (no abstain channel: deviation 2);
- the reply is parsed into a vega-shaped answer; ``parse_reply`` then decides OK / NOT_VISIBLE / INVALID_ID as for Vega.

Status mapping (#834 §7): JSON with an option key -> OK / NOT_VISIBLE; not JSON or not an option -> INVALID_ID; HTTP error
(after one transport retry) or ``finish_reason != 'stop'`` -> ERROR. OpenAI calls run only through ``ApiGuard.run``; a guard
denial raises ``GuardDenied`` (BaseException) so the runner stops instead of recording an ERROR.
"""
from __future__ import annotations

import base64
import io
import json
import re
import time
from typing import Any, Callable

from amidst.evaluation import e8_vega as V

SCHEMA_ADAPTER = 'e8b_vispatrol_adapter_v1'
SYSTEM_PROMPT = ('You match a target person across surveillance cameras. Identity is UNCONFIRMED. '
                 'Look at the picture and answer the question with exactly one option key from the list. '
                 'Reply with a JSON object only: {"choice": "<option key>", "confidence": <number from 0 to 1>}.')
IMAGE_LABEL = '[PICTURE]'
OAI_MODEL = 'gpt-6.1-terra'          # D237 default
OAI_CALLER = 'e8b_vispatrol'
OAI_MAX_OUT = 300
OAI_JPEG_QUALITY = 92
OAI_DETAIL = 'high'
OAI_MAX_USD = 2.00                    # #834 §6: per-group cap (dry-run worst case 0.743)
QWEN_MAX_NEW = 64
QWEN_REPO = 'Qwen/Qwen2.5-VL-7B-Instruct'
QWEN_REVISION = 'cc594898137f460bfe9f0759e9844b3ce807cfb5'   # same pin as E8 r1 (notebooks/e8_colab_eval.ipynb)
_JSON_OBJ = re.compile(r'\{.*\}', re.S)


class GuardDenied(BaseException):
    """ApiGuard refused a call (budget, cap, rate, disabled). A BaseException on purpose: ``e8_vega.ask_once`` turns every
    ``Exception`` into an ERROR record and goes on, but a denial must stop the run (#834 §6: stop at the guard or the cap)."""


class ReaderOOM(BaseException):
    """CUDA out of memory in the Qwen reader. Must stop the notebook (#834 §6: on an L4 OOM rerun the whole group on an A100,
    recorded as a deviation), so it is not an ``Exception`` that ``ask_once`` would record as ERROR."""


FIRST_CHECK_N = 10
FIRST_CHECK_MAX_BAD = 8              # #834 §6: >= 8 of the first 10 ERROR / INVALID_ID -> stop


def first10_check(records: list[dict]) -> dict:
    """``e8_vega.first_check`` (option order and ID -> box mapping; raises) plus #834 §6: >= 8 ERROR / INVALID_ID among the first 10
    -> stop (fix only the adapter, rerun the whole group as r1b)."""
    fc = V.first_check(records, FIRST_CHECK_N)
    bad = fc['statuses']['ERROR'] + fc['statuses']['INVALID_ID']
    if bad >= FIRST_CHECK_MAX_BAD:
        raise RuntimeError(f'FIRST_CHECK_TOO_MANY_FAILURES {bad}/{fc["n"]} {fc["statuses"]}: stop, fix only the adapter, rerun as r1b')
    return fc


def user_text(questions: dict) -> str:
    """The Vega r2 question, unchanged, with the options listed (keys in the order sent)."""
    q = questions[V.QUESTION]
    lines = [f'- {k}: {v}' for k, v in q['criteria'].items()]
    return q['instructions'] + '\nOptions:\n' + '\n'.join(lines)


def parse_text(text: Any, questions: dict) -> dict:
    """Model text -> vega-shaped answer. Choice = the JSON ``choice`` (the first ``{...}`` in the text, so a code fence is fine; a
    bare option key is accepted too); anything else gives ``choice=None`` and ``parse_reply`` records INVALID_ID. ``abstain`` is
    always False (no abstain channel, #834 §7 item 2)."""
    keys = list(questions[V.QUESTION]['criteria'])
    s = text.strip() if isinstance(text, str) else ''
    obj = None
    for cand in (s, (m.group(0) if (m := _JSON_OBJ.search(s)) else None)):
        if not cand:
            continue
        try:
            obj = json.loads(cand)
            break
        except ValueError:
            continue
    choice, conf, err = None, None, None
    if isinstance(obj, dict):
        c = obj.get('choice')
        choice = c.strip() if isinstance(c, str) else None
        try:
            conf = float(obj['confidence']) if obj.get('confidence') is not None else None
        except (TypeError, ValueError):
            conf = None
        if choice is None:
            err = 'NO_CHOICE'
    elif s in keys:
        choice = s
    else:
        err = 'UNPARSEABLE'
    if choice is not None and choice not in keys:
        err = 'NOT_AN_OPTION'
    return {'choice': choice, 'confidence': conf, 'abstain': False, 'raw_text': s[:2000], 'parse_error': err}


def jpeg_data_url(image, quality: int = OAI_JPEG_QUALITY) -> tuple[str, int]:
    buf = io.BytesIO()
    image.convert('RGB').save(buf, format='JPEG', quality=quality)
    b = buf.getvalue()
    return 'data:image/jpeg;base64,' + base64.b64encode(b).decode('ascii'), len(b)


def estimate_prompt_tokens(questions: dict, image_size: tuple[int, int]) -> int:
    """ApiGuard pre-call estimate: text chars // 3 (conservative) + the high-detail tile count of the picture."""
    import math
    w, h = image_size
    s = min(1.0, 2048 / max(w, h)); w, h = w * s, h * s
    s = min(1.0, 768 / min(w, h)); w, h = w * s, h * s
    img = 85 + 170 * math.ceil(w / 512) * math.ceil(h / 512)
    return (len(SYSTEM_PROMPT) + len(user_text(questions))) // 3 + img + 20


def oai_body(questions: dict, data_url: str, model: str = OAI_MODEL, max_out: int = OAI_MAX_OUT) -> dict:
    return {'model': model, 'max_completion_tokens': int(max_out), 'response_format': {'type': 'json_object'},
            'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                         {'role': 'user', 'content': [{'type': 'text', 'text': user_text(questions)},
                                                      {'type': 'image_url', 'image_url': {'url': data_url, 'detail': OAI_DETAIL}}]}]}


def openai_post(body: dict, timeout_s: float = 60.0, env=None) -> dict:
    """One Chat Completions call (key read only here, inside ``ApiGuard.run``). Returns the parsed JSON body."""
    import os
    import urllib.error
    from amidst.q1q5.agent_providers import OPENAI_CHAT_URL, default_http_transport
    env = os.environ if env is None else env
    key = (env.get('OPENAI_API_KEY') or '').strip()
    if not key:
        raise PermissionError('NO_API_KEY')
    try:
        _s, raw = default_http_transport(url=OPENAI_CHAT_URL, headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
                                         body=json.dumps(body).encode(), timeout_s=timeout_s)
    except urllib.error.HTTPError as exc:            # never echo the body: it could carry request details
        raise RuntimeError(f'HTTP_{exc.code}') from None
    return json.loads(raw)


def openai_ask(guard, *, model: str = OAI_MODEL, post: Callable[[dict], dict] = openai_post, retries: int = 1,
               clock: Callable[[], float] = time.perf_counter) -> Callable:
    """``ask`` for ``e8_vega``: one guarded call per request (plus one retry on transport errors only). The reply's top level
    carries usage, cost, finish reason, API latency and attempts (saved verbatim in the record's ``raw.reply_top``)."""
    def ask(image, questions):
        url, nbytes = jpeg_data_url(image)
        body = oai_body(questions, url, model)
        est = estimate_prompt_tokens(questions, image.size)
        last_exc = None
        for attempt in range(1, retries + 2):
            t0 = clock()
            try:
                res = guard.run(OAI_CALLER, model, est, OAI_MAX_OUT, lambda: _unpack(post(body)))
            except (OSError, TimeoutError, RuntimeError) as exc:     # transport: retry once (each attempt is charged by the guard)
                last_exc = exc
                continue
            if not res.allowed:
                raise GuardDenied(str(res.reason))
            data, api_s = res.value, clock() - t0
            ch = (data.get('choices') or [{}])[0]
            usage = data.get('usage') or {}
            finish = ch.get('finish_reason')
            text = (ch.get('message') or {}).get('content')
            top = {'adapter': SCHEMA_ADAPTER, 'backend': 'openai', 'model': data.get('model') or model, 'finish_reason': finish,
                   'prompt_tokens': usage.get('prompt_tokens'), 'completion_tokens': usage.get('completion_tokens'),
                   'reasoning_tokens': ((usage.get('completion_tokens_details') or {}).get('reasoning_tokens')),
                   'cached_tokens': ((usage.get('prompt_tokens_details') or {}).get('cached_tokens')),
                   'cost_usd': res.est_cost_usd, 'est_prompt_tokens': est, 'api_s': round(api_s, 4), 'attempts': attempt,
                   'image_jpeg_bytes': nbytes}
            if finish != 'stop':        # #834 §7: finish_reason != stop -> ERROR; no 'answers' key keeps usage and cost in raw
                return {**top, 'error': f'FINISH_{finish}', 'raw_text': (text or '')[:2000] if isinstance(text, str) else None}
            return {'answers': {V.QUESTION: parse_text(text, questions)}, **top}
        raise last_exc  # type: ignore[misc]
    return ask


def _unpack(data: dict):
    usage = data.get('usage') or {}
    pt, ct = usage.get('prompt_tokens'), usage.get('completion_tokens')
    return data, pt if type(pt) is int else None, ct if type(ct) is int else None


def qwen_ask(fn, *, accelerated: bool = True, max_new: int = QWEN_MAX_NEW) -> Callable:
    """``ask`` for ``e8_vega`` on ``e7_decider_eval.build_qwen_vl_inference_fn``: one image (the mosaic), greedy decoding."""
    def ask(image, questions):
        try:
            text = fn.raw(SYSTEM_PROMPT, user_text(questions), [(IMAGE_LABEL, image)], max_new, accelerated)
        except Exception as exc:
            if type(exc).__name__ == 'OutOfMemoryError' or 'CUDA out of memory' in str(exc):
                raise ReaderOOM(f'{type(exc).__name__}: {str(exc)[:200]}') from None
            raise
        rt = getattr(fn, 'last_runtime', None)
        return {'answers': {V.QUESTION: parse_text(text, questions)}, 'adapter': SCHEMA_ADAPTER, 'backend': 'qwen',
                'runtime': rt}
    return ask


def mock_ask(image, questions):
    """Deterministic stand-in (tests, SMOKE): the vega mock's choice returned as JSON text through ``parse_text``."""
    out = V.mock_vega(image, questions)
    c = out['answers'][V.QUESTION]['choice']
    return {'answers': {V.QUESTION: parse_text(json.dumps({'choice': c, 'confidence': 0.5}), questions)}, 'adapter': SCHEMA_ADAPTER,
            'backend': 'mock'}


def provenance(backend: str) -> dict:
    if backend == 'openai':
        return {'backend': 'openai', 'model': OAI_MODEL, 'endpoint': 'chat.completions', 'response_format': 'json_object',
                'detail': OAI_DETAIL, 'jpeg_quality': OAI_JPEG_QUALITY, 'max_completion_tokens': OAI_MAX_OUT, 'adapter': SCHEMA_ADAPTER,
                'system_prompt': SYSTEM_PROMPT}
    if backend == 'qwen':
        return {'backend': 'qwen', 'hf_repo_id': QWEN_REPO, 'hf_revision': QWEN_REVISION, 'max_new_tokens': QWEN_MAX_NEW,
                'decoding': 'greedy', 'adapter': SCHEMA_ADAPTER, 'system_prompt': SYSTEM_PROMPT}
    return {'backend': backend, 'adapter': SCHEMA_ADAPTER}
