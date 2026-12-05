import json
import subprocess
import sys
from pathlib import Path

import pytest

from amidst import paths
from amidst.q1q5 import api_budget as ab
from amidst.q1q5 import nl_query_parse as nlp

PRICES = {'astra6': {'input_usd_per_mtok': 1.0, 'output_usd_per_mtok': 2.0}}
FAKE_KEY = 'sk-test-SECRET-1234567890'


def guard(tmp_path, now=None, **kw):
    base = dict(enabled=True, max_usd_total=10.0, prices=PRICES)
    base.update(kw)
    clock = (lambda: now[0]) if now else (lambda: 1_800_000_000.0)
    return ab.ApiGuard(ab.GuardConfig(**base), usage_dir=tmp_path, clock=clock)


def ok(pt=100, ct=50):
    return lambda: ('v', pt, ct)


def test_default_config_is_closed_and_zero():
    c = ab.GuardConfig.from_env({})
    assert c.enabled is False and c.max_usd_total == 0.0


def test_server_off_denies_and_never_calls(tmp_path):
    g = ab.ApiGuard(ab.GuardConfig(prices=PRICES), usage_dir=tmp_path)
    called = []
    r = g.run('t', 'astra6', 100, 50, lambda: called.append(1) or ('v', 1, 1))
    assert (r.allowed, r.reason, called) == (False, 'API_DISABLED', [])


def test_total_zero_denies_everything(tmp_path):
    g = guard(tmp_path, max_usd_total=0.0)
    assert g.run('t', 'astra6', 10, 10, ok()).reason == 'TOTAL_BUDGET'


def test_unpriced_model_denied(tmp_path):
    assert guard(tmp_path).run('t', 'sol6.1', 10, 10, ok()).reason == 'PRICE_UNKNOWN'


def test_per_call_caps(tmp_path):
    g = guard(tmp_path, max_tokens_per_call=100)
    assert g.run('t', 'astra6', 90, 20, ok()).reason == 'PER_CALL_TOKEN_CAP'
    g = guard(tmp_path, max_usd_per_call=0.0001)
    assert g.run('t', 'astra6', 1000, 1000, ok()).reason == 'PER_CALL_COST_CAP'


def test_rate_limit_then_recovers(tmp_path):
    now = [1_800_000_000.0]
    g = guard(tmp_path, now, max_calls_per_min=2)
    assert g.run('t', 'astra6', 10, 10, ok()).allowed and g.run('t', 'astra6', 10, 10, ok()).allowed
    assert g.run('t', 'astra6', 10, 10, ok()).reason == 'RATE_LIMIT'
    now[0] += 61
    assert g.run('t', 'astra6', 10, 10, ok()).allowed


def test_daily_caps(tmp_path):
    g = guard(tmp_path, max_calls_per_day=2)
    g.run('t', 'astra6', 10, 10, ok())
    g.run('t', 'astra6', 10, 10, ok())
    assert g.run('t', 'astra6', 10, 10, ok()).reason == 'DAILY_CALL_CAP'
    g = guard(tmp_path / 'b', max_usd_per_day=0.0005)
    assert g.run('t', 'astra6', 100, 100, ok(100, 100)).allowed   # 0.0003
    assert g.run('t', 'astra6', 100, 100, ok(100, 100)).reason == 'DAILY_COST_CAP'


def test_total_budget_counts_ledger_across_restarts(tmp_path):
    g = guard(tmp_path, max_usd_total=0.0005)
    assert g.run('t', 'astra6', 100, 100, ok(100, 100)).allowed
    g2 = guard(tmp_path, max_usd_total=0.0005)   # new process, same ledger
    assert g2.run('t', 'astra6', 100, 100, ok()).reason == 'TOTAL_BUDGET'


def test_error_is_charged_at_estimate_and_reraised(tmp_path):
    g = guard(tmp_path)

    def boom():
        raise RuntimeError('x')
    with pytest.raises(RuntimeError):
        g.run('t', 'astra6', 1000, 1000, boom)
    row = json.loads(g.ledger_path.read_text().splitlines()[-1])
    assert row['outcome'] == 'ERROR' and row['est_cost_usd'] == pytest.approx(0.003)


def test_ledger_has_no_key_or_prompt_and_only_whitelisted_fields(tmp_path):
    g = guard(tmp_path)
    g.run('nl_parse', 'astra6', 10, 10, ok())
    g.run('nl_parse', 'astra6', 10**6, 10, ok())   # denied row
    text = g.ledger_path.read_text()
    assert FAKE_KEY not in text
    for line in text.splitlines():
        assert set(json.loads(line)) == {'ts', 'caller', 'model', 'outcome', 'reason', 'prompt_tokens', 'completion_tokens', 'cached_tokens', 'est_cost_usd'}
    with pytest.raises(ValueError):
        g.run('bad caller with key ' + FAKE_KEY, 'astra6', 1, 1, ok())


def test_dry_run_estimate_math_and_cap_report():
    out = ab.estimate_run(questions=16, model='astra6', avg_prompt_tokens=1500, avg_output_tokens=300, calls_per_question=3,
                          prices=PRICES, config=ab.GuardConfig())
    assert out['calls'] == 48 and out['est_cost_per_call_usd'] == pytest.approx(0.0021) and out['est_total_usd'] == pytest.approx(0.1008)
    assert 'TOTAL_BUDGET' in out['would_exceed']
    assert ab.estimate_run(questions=1, model='nope', avg_prompt_tokens=1, avg_output_tokens=1, prices=PRICES)['price_known'] is False


def test_dry_run_cli(tmp_path):
    pf = tmp_path / 'p.json'
    pf.write_text(json.dumps({'models': PRICES}))
    root = Path(__file__).resolve().parents[2]
    r = subprocess.run([sys.executable, str(root / 'scripts/api_budget_estimate.py'), '--questions', '10', '--model', 'astra6',
                        '--avg-prompt-tokens', '1000', '--avg-output-tokens', '200', '--prices-file', str(pf)],
                       capture_output=True, text=True, check=True, env={'PATH': '/usr/bin:/bin'})
    assert json.loads(r.stdout)['est_total_usd'] == pytest.approx(0.014)


# ---- NL wiring -------------------------------------------------------------------------------------------------
class FakeNl:
    model = 'astra6'

    def parse(self, text, vocab, timeout_ms):
        return nlp.ClientResult({'action': None, 'location': [], 'target': [], 'time': None, 'unrecognized': []}, 100, 50, 0.0002)


VOCAB = type('V', (), {'region_ids': (), 'target_labels': ()})()


def test_nl_server_off_falls_back_with_reason(tmp_path):
    env = {'OPENAI_API_KEY': FAKE_KEY}   # key present but server switch absent
    clients = nlp.clients_from_environment(env, guard=ab.ApiGuard(ab.GuardConfig.from_env(env), usage_dir=tmp_path))
    assert isinstance(clients['API'], ab.DisabledApiClient)
    with pytest.raises(nlp.NlClientError) as e:
        clients['API'].parse('找人', None, 1000)
    assert e.value.code == 'API_DISABLED'


def test_nl_guarded_client_denies_with_total_zero_and_allows_when_set(tmp_path):
    g = guard(tmp_path, max_usd_total=0.0)
    c = ab.GuardedNlClient(FakeNl(), g)
    with pytest.raises(nlp.NlClientError) as e:
        c.parse('找人', VOCAB, 1000)
    assert e.value.code == 'TOTAL_BUDGET'
    c = ab.GuardedNlClient(FakeNl(), guard(tmp_path / 'b'))
    assert c.parse('找人', VOCAB, 1000).prompt_tokens == 100


# ---- review fixes ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('bad', [{'input_usd_per_mtok': float('nan'), 'output_usd_per_mtok': 1}, {'input_usd_per_mtok': -1, 'output_usd_per_mtok': 1},
                                 {'input_usd_per_mtok': float('inf'), 'output_usd_per_mtok': 1}, {'input_usd_per_mtok': 'x', 'output_usd_per_mtok': 1}])
def test_bad_price_is_unknown_not_free(tmp_path, bad):
    g = guard(tmp_path, prices={'astra6': bad})
    assert g.run('t', 'astra6', 10, 10, ok()).reason == 'PRICE_UNKNOWN'


def test_negative_reported_usage_is_charged_worst_case(tmp_path):
    g = guard(tmp_path)
    g.run('t', 'astra6', 1000, 1000, lambda: ('v', -10**6, -10**6))
    assert json.loads(g.ledger_path.read_text().splitlines()[-1])['est_cost_usd'] == pytest.approx(0.003)


def test_ledger_write_failure_keeps_counting(tmp_path):
    ro = tmp_path / 'ro'
    ro.mkdir()
    ro.chmod(0o555)   # ledger missing and not creatable -> every append fails
    try:
        g = ab.ApiGuard(ab.GuardConfig(enabled=True, max_usd_total=0.0005, prices=PRICES), usage_dir=ro)
        if (ro / 'probe').exists() or not _unwritable(ro):
            pytest.skip('directory permissions not enforced (root?)')
        assert g.run('t', 'astra6', 100, 100, ok(100, 100)).allowed
        assert g.run('t', 'astra6', 100, 100, ok(100, 100)).reason == 'TOTAL_BUDGET'
    finally:
        ro.chmod(0o755)


def test_unreadable_ledger_denies(tmp_path):
    g = guard(tmp_path)
    g.ledger_path.mkdir()   # exists but is a directory -> read fails with OSError
    called = []
    r = g.run('t', 'astra6', 10, 10, lambda: called.append(1) or ('v', 1, 1))
    assert (r.allowed, r.reason, called) == (False, 'LEDGER_UNAVAILABLE', [])


def test_concurrent_calls_never_exceed_total(tmp_path):
    import threading
    import time
    g = guard(tmp_path, max_usd_total=0.0007, max_calls_per_min=1000, max_calls_per_day=1000)   # each call reserves 0.0003 -> at most 2 fit

    def slow():
        time.sleep(0.05)
        return 'v', 100, 100
    results = []
    ts = [threading.Thread(target=lambda: results.append(g.run('t', 'astra6', 100, 100, slow))) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sum(r.allowed for r in results) == 2


def test_shared_guard_is_one_instance_per_config():
    env = {'AMIDST_API_ENABLED': '1', 'AMIDST_API_MAX_USD_TOTAL': '1'}
    assert ab.shared_guard(env) is ab.shared_guard(dict(env))


def _unwritable(d):
    try:
        (d / 'probe').write_text('x')
    except OSError:
        return True
    (d / 'probe').unlink()
    return False


CACHE_PRICES = {'astra6': {**PRICES['astra6'], 'cached_input_usd_per_mtok': 0.05}}


@pytest.mark.parametrize('usage', [
    {'prompt_tokens_details': {'cached_tokens': 700}},
    {'input_tokens_details': {'cached_tokens': 700}},
    {'cached_tokens': 700},
])
@pytest.mark.parametrize('encoded', [False, True])
def test_response_usage_cache_discount_and_ledger(tmp_path, usage, encoded):
    value = {'usage': usage, 'text': FAKE_KEY}
    if encoded:
        value = json.dumps(value).encode()
    g = guard(tmp_path, prices=CACHE_PRICES)
    out = g.run('t', 'astra6', 1000, 100, lambda: (value, 1000, 100))
    assert out.value == value
    assert out.est_cost_usd == pytest.approx((300 + 700 * 0.05 + 100 * 2) / 1e6)
    row = json.loads(g.ledger_path.read_text())
    assert row['cached_tokens'] == 700
    assert row['prompt_tokens'] == 1000
    assert FAKE_KEY not in g.ledger_path.read_text()


@pytest.mark.parametrize('cached', [None, -1, 1001, True, 700.0, '700', {}, []])
def test_invalid_cache_count_keeps_uncached_price(tmp_path, cached):
    g = guard(tmp_path, prices=CACHE_PRICES)
    out = g.run('t', 'astra6', 1000, 100, lambda: ('v', 1000, 100, cached))
    assert out.est_cost_usd == pytest.approx(0.0012)
    assert json.loads(g.ledger_path.read_text())['cached_tokens'] is None


@pytest.mark.parametrize('price', [None, -1, float('nan'), float('inf'), 2, 'bad'])
def test_missing_invalid_cache_price_keeps_uncached_price(tmp_path, price):
    prices = {'astra6': {**PRICES['astra6'], 'cached_input_usd_per_mtok': price}}
    g = guard(tmp_path, prices=prices)
    out = g.run('t', 'astra6', 1000, 100, lambda: ('v', 1000, 100, 700))
    assert out.est_cost_usd == pytest.approx(0.0012)
    assert json.loads(g.ledger_path.read_text())['cached_tokens'] == 700


@pytest.mark.parametrize('cached', [0, 1000])
def test_cache_zero_and_full_boundaries(tmp_path, cached):
    g = guard(tmp_path, prices=CACHE_PRICES)
    out = g.run('t', 'astra6', 1000, 100, lambda: ('v', 1000, 100, cached))
    assert out.est_cost_usd == pytest.approx(((1000-cached) + cached*0.05 + 200)/1e6)


def test_dry_run_and_preflight_ignore_potential_cache(tmp_path):
    cfg = ab.GuardConfig(enabled=True, max_usd_total=10, max_usd_per_call=0.001, prices=CACHE_PRICES)
    estimate = ab.estimate_run(questions=1, model='astra6', avg_prompt_tokens=1000, avg_output_tokens=100,
                               prices=CACHE_PRICES, config=cfg)
    assert estimate['est_cost_per_call_usd'] == pytest.approx(0.0012)
    assert estimate['would_exceed'] == ['PER_CALL_COST_CAP']
    g = ab.ApiGuard(cfg, usage_dir=tmp_path)
    assert g.run('t', 'astra6', 1000, 100, lambda: pytest.fail('must not call')).reason == 'PER_CALL_COST_CAP'


def test_mixed_old_and_cache_ledger_restart_keeps_historical_cost(tmp_path):
    g = guard(tmp_path, prices=CACHE_PRICES, max_usd_total=0.002)
    old = {'ts': '2027-01-15T08:00:00Z', 'outcome': 'OK', 'est_cost_usd': 0.0006}
    old_line = json.dumps(old) + '\n'
    g.ledger_path.write_text(old_line)
    assert g.run('t', 'astra6', 1000, 100, lambda: ('v', 1000, 100, 700)).allowed
    restarted = guard(tmp_path, prices=CACHE_PRICES, max_usd_total=0.002)
    assert restarted.run('t', 'astra6', 1000, 100, ok()).reason == 'TOTAL_BUDGET'
    assert g.ledger_path.read_text().startswith(old_line)


def test_unknown_usage_and_errors_stay_worst_case_with_cache_prices(tmp_path):
    g = guard(tmp_path, prices=CACHE_PRICES)
    result = g.run('t', 'astra6', 1000, 100, lambda: ({'usage': {'cached_tokens': 700}}, None, None))
    assert result.est_cost_usd == pytest.approx(0.0012)
    def boom():
        raise RuntimeError('provider failed')
    with pytest.raises(RuntimeError):
        g.run('t', 'astra6', 1000, 100, boom)
    assert json.loads(g.ledger_path.read_text().splitlines()[-1])['est_cost_usd'] == pytest.approx(0.0012)


@pytest.mark.parametrize('value', [None, 'not json', b'\xff', {'usage': []}, {'usage': {'input_tokens_details': []}}])
def test_malformed_response_usage_is_unknown(value):
    assert ab.response_cached_tokens(value, 1000) is None


# ---- audio pricing (#836): per-character TTS and per-minute transcription through the same guard ----
AUDIO_PRICES = {'tts-1-hd': {'usd_per_mchar': 30.0}, 'gpt-4o-mini-tts': {'usd_per_audio_minute': 0.015},
                'whisper-1': {'usd_per_audio_minute': 0.006}, 'bad': {'usd_per_mchar': 'x'}}


def audio_guard(tmp_path, **kw):
    return guard(tmp_path, prices=AUDIO_PRICES, **kw)


def test_estimate_audio_cost_per_char_and_minute_and_unusable():
    assert ab.estimate_audio_cost(AUDIO_PRICES, 'tts-1-hd', characters=1000) == pytest.approx(0.03)
    assert ab.estimate_audio_cost(AUDIO_PRICES, 'whisper-1', minutes=2.5) == pytest.approx(0.015)
    for bad in (dict(model='tts-1-hd', minutes=1), dict(model='whisper-1', characters=10), dict(model='nope', characters=1),
                dict(model='bad', characters=1), dict(model='tts-1-hd', characters=-1), dict(model='tts-1-hd', characters=float('nan')),
                dict(model='tts-1-hd', characters=True), dict(model='tts-1-hd')):
        assert ab.estimate_audio_cost(AUDIO_PRICES, bad.pop('model'), **bad) is None


def test_run_audio_charges_and_records_quantity_only(tmp_path):
    g = audio_guard(tmp_path)
    r = g.run_audio('tts_demo', 'tts-1-hd', characters=200, fn=lambda: b'audio-bytes')
    assert (r.allowed, r.value) == (True, b'audio-bytes') and r.est_cost_usd == pytest.approx(0.006)
    row = json.loads(g.ledger_path.read_text().splitlines()[-1])
    assert row['caller'] == 'tts_demo' and row['model'] == 'tts-1-hd' and row['outcome'] == 'OK' and row['characters'] == 200
    assert row['est_cost_usd'] == pytest.approx(0.006) and row['prompt_tokens'] is None and 'audio-bytes' not in json.dumps(row)


def test_run_audio_denials_never_call(tmp_path):
    called = []
    fn = lambda: called.append(1) or 'x'
    assert ab.ApiGuard(ab.GuardConfig(prices=AUDIO_PRICES), usage_dir=tmp_path).run_audio('t', 'tts-1-hd', characters=1, fn=fn).reason == 'API_DISABLED'
    assert audio_guard(tmp_path).run_audio('t', 'unknown', characters=1, fn=fn).reason == 'PRICE_UNKNOWN'
    assert audio_guard(tmp_path, max_usd_total=0.0).run_audio('t', 'tts-1-hd', characters=1, fn=fn).reason == 'TOTAL_BUDGET'
    assert audio_guard(tmp_path, max_usd_per_call=0.001).run_audio('t', 'tts-1-hd', characters=1000, fn=fn).reason == 'PER_CALL_COST_CAP'
    assert called == []
    rows = [json.loads(x) for x in audio_guard(tmp_path).ledger_path.read_text().splitlines()]
    assert all(r['outcome'] == 'DENIED' for r in rows) and rows[-1]['characters'] == 1000


def test_run_audio_error_is_charged_and_reraised_and_counts_toward_total(tmp_path):
    g = audio_guard(tmp_path, max_usd_total=0.05)
    def boom():
        raise RuntimeError('provider down')
    with pytest.raises(RuntimeError):
        g.run_audio('t', 'whisper-1', minutes=5, fn=boom)          # 0.03 charged
    row = json.loads(g.ledger_path.read_text().splitlines()[-1])
    assert row['outcome'] == 'ERROR' and row['est_cost_usd'] == pytest.approx(0.03) and row['audio_minutes'] == 5
    assert g.run_audio('t', 'whisper-1', minutes=5, fn=lambda: 'x').reason == 'TOTAL_BUDGET'   # 0.03 + 0.03 > 0.05


def test_estimate_audio_run_dry_run():
    cfg = ab.GuardConfig(enabled=True, max_usd_total=0.01, prices=AUDIO_PRICES)
    out = ab.estimate_audio_run(model='tts-1-hd', calls=3, characters_per_call=1000, prices=AUDIO_PRICES, config=cfg)
    assert out['price_known'] and out['est_total_usd'] == pytest.approx(0.09) and 'TOTAL_BUDGET' in out['would_exceed']
    assert ab.estimate_audio_run(model='nope', calls=1, characters_per_call=1, prices=AUDIO_PRICES)['price_known'] is False


def test_audio_price_table_is_dated_sourced_and_loads(tmp_path):
    doc = json.loads((Path(__file__).resolve().parents[2] / 'configs/agent_eval/audio_price_table_v1.json').read_text('utf-8'))
    assert doc['date'] == '2026-11-29' and doc['source'].startswith('https://developers.openai.com/') and doc['status'] == 'PINNED'
    assert ab.estimate_audio_cost(doc['models'], 'tts-1', characters=1_000_000) == pytest.approx(15.0)
    assert ab.estimate_audio_cost(doc['models'], 'gpt-4o-mini-tts', minutes=1) == pytest.approx(0.015)


def test_legacy_agent_requires_designated_shared_ledger_in_shared_checkout(tmp_path, monkeypatch):
    monkeypatch.delenv("AMIDST_ROOT", raising=False)
    monkeypatch.delenv("AMIDST_API_USAGE_DIR", raising=False)
    monkeypatch.setattr(paths, "PACKAGE_ROOT", tmp_path)
    default = tmp_path / "local/evidence/api-usage"
    monkeypatch.setattr(ab, "default_usage_dir", lambda: default)
    assert ab.research_usage_dir() == default

    monkeypatch.setenv("AMIDST_ROOT", str(tmp_path / "source"))
    with pytest.raises(PermissionError, match="AMIDST_API_USAGE_DIR"):
        ab.research_usage_dir()

    monkeypatch.delenv("AMIDST_ROOT")
    alternates = tmp_path / ".git/objects/info/alternates"
    alternates.parent.mkdir(parents=True)
    alternates.touch()
    with pytest.raises(PermissionError, match="AMIDST_API_USAGE_DIR"):
        ab.research_usage_dir()

    shared = tmp_path / "approved/api-usage"
    monkeypatch.setenv("AMIDST_API_USAGE_DIR", str(shared))
    assert ab.research_usage_dir() == shared
    assert not default.exists()
