"""Focused offline checks. No model, video or evaluation labels required."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/evaluation/openai_full_950.py"
spec = importlib.util.spec_from_file_location("full950", SCRIPT)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


def parse(tmp_path, rows):
    p = SimpleNamespace(
        MODEL="model",
        DETAIL="low",
        config_fingerprint=lambda *args: "config",
        N5=SimpleNamespace(pair_fp=lambda x: x["pair_id"], p_same_of=lambda *args: 0.5),
    )
    v = SimpleNamespace(
        number=float, probability=float, Answer=lambda *args: args, RAW_LR={"CANNOT_TELL": 1.0}
    )
    path = tmp_path / "answers"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return run.checked_answers(p, v, [{"pair_id": "one"}], path)[0]["one"]


ROW = dict(
    pair_id="one",
    reader="openai",
    config_fp="config",
    pair_fp="one",
    order=0,
    status="VALID",
    model="model",
    detail="low",
    answer="CANNOT_TELL",
    confidence=0.7,
    api_s=2.31,
    p_same=0.5,
)


def test_measured_clock_and_abstention(tmp_path):
    assert parse(tmp_path, [ROW]) == ("CANNOT_TELL", 0.5, 2.31)
    assert parse(tmp_path, [dict(ROW, status="ERROR")]) == (None, None, None)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [ROW, ROW],
        [dict(ROW, pair_id="two")],
        [dict(ROW, api_s=-1)],
        [dict(ROW, reader="mock")],
        [dict(ROW, pair_fp="different")],
        [dict(ROW, model="another")],
        [dict(ROW, p_same=0.9)],
    ],
)
def test_reject_mixed_or_incomplete(tmp_path, rows):
    with pytest.raises(ValueError):
        parse(tmp_path, rows)


def test_unpinned_helper_is_rejected_before_import(tmp_path):
    name = next(iter(run.PINS))
    (tmp_path / (name + ".py")).write_text("raise RuntimeError")
    with pytest.raises(ValueError, match="hash mismatch"):
        run.pinned(tmp_path, name)


def test_replay_export_uses_inference_path_only(tmp_path, monkeypatch):
    arm = "calibrated-dt-tau0.2"
    rows = [{"tick": 0, "decision_source": "N1_JOINT"}]

    def replay(p, v, evidence, out, case_id):
        assert case_id == "E6-S03"
        return (
            {arm: {case_id: rows}},
            {arm: {"rows_sha256": {case_id: "rows-hash"}}},
            {"clock": {
                "id": "live-E6-S03-5hz-v1",
                "tick_us": 200_000,
                "case_inputs": {"rgb_index_sha256": "rgb-hash"},
                "b1_rows_source_sha256": "b1-rows-hash",
                "replay_observations_sha256": "observations-hash",
            }},
        )

    monkeypatch.setattr(run, "replay", replay)
    (tmp_path / "answers.jsonl").write_text("[]")
    graph = tmp_path / "graph"
    graph.write_bytes(b"{}")
    n = SimpleNamespace(
        PARAMS={"dt_s": 0.2}, B1_GRAPH=graph, PACK_MANIFEST_SHA="pack-hash",
        dump_bytes=lambda value: json.dumps(value, sort_keys=True).encode(),
    )
    v = SimpleNamespace(
        N=n, PAIRS_SHA="pairs-hash", REID_SHA="reid-hash", DT_GRAPH_SHA="dt-hash",
        sha=lambda raw: "file-hash",
    )
    model = SimpleNamespace(MODEL="gpt-6.1-terra")
    output = tmp_path / "replay.json"
    payload = run.export_case(model, v, tmp_path, tmp_path, "E6-S03", output)
    assert json.loads(output.read_bytes()) == payload
    assert payload["tick_us"] == 200_000
    assert payload["identity"] == "UNCONFIRMED"
    assert payload["arms"][arm]["rows"] == rows
    assert payload["arms"][arm]["rows_sha256"] == "rows-hash"
    assert payload["arms"][arm]["parameters"] == dict(tau_show=0.2, dt_prior=True, lr_field="lr")
    with pytest.raises(FileExistsError):
        run.export_case(model, v, tmp_path, tmp_path, "E6-S03", output)


@pytest.fixture
def collection(tmp_path, monkeypatch):
    from amidst.q1q5 import api_budget as ab

    evidence = tmp_path
    out = evidence / "openai-full-950"
    out.mkdir()
    (out / "answers.jsonl").touch()
    ids = [f"old-{i}" for i in range(160)] + [f"fresh-{i}" for i in range(5)]
    pairs = [{"pair_id": key} for key in ids]
    good = dict(
        status="VALID", model="gpt-6.1-terra", detail="low", answer="SAME",
        confidence=0.9, api_s=1.5, p_same=0.9,
    )
    records = {key: dict(good, reused_937=True) for key in ids[:160]}
    commands = []
    failure = set()

    def load_answers(path, **kwargs):
        if path.parent.name == "tracker-propb-20261205":
            return {key: {"status": "VALID"} for key in ids[:160]}
        return records.copy()

    def make_reader(*args, **kwargs):
        commands.append(("reader",))
        return object()

    def ask(*args, limit, workers, **kwargs):
        todo = [key for key in ids if key not in records]
        attempted = todo[:limit]
        commands.append(("send", tuple(attempted), workers))
        for key in attempted:
            records[key] = dict(good, status="ERROR") if key in failure else dict(good)
        return {"stopped": False}

    cfg = ab.GuardConfig(enabled=True, max_usd_total=5.0)
    monkeypatch.setattr(ab, "ApiGuard", lambda *args, **kwargs: SimpleNamespace(_rows=lambda: []))
    monkeypatch.setattr(ab, "estimate_run", lambda **kwargs: {"would_exceed": [], "est_total_usd": 0})
    p = SimpleNamespace(
        MODEL="gpt-6.1-terra", DETAIL="low", config_fingerprint=lambda *args: "fp",
        N5=SimpleNamespace(
            Crops=lambda *args: object(), cumulative_since_baseline=lambda *a, **kw: {"current_usd_exact": 0},
            SendGate=object, p_same_of=lambda *args: 0.9,
        ),
        load_answers=load_answers, dump=lambda *args: None, runtime_cap=lambda *args: 5,
        guard_config=lambda *args: cfg, openai_reader=make_reader, ask=ask,
    )
    v = SimpleNamespace(
        read_pinned=lambda *args: json.dumps({"pairs": pairs}).encode(), PAIRS_SHA="sha",
        number=float, probability=float, RAW_LR={"SAME": 1.0}, Answer=lambda *args: args,
    )
    collect = lambda limit: run.collect(p, v, evidence, out, True, limit)
    collect.evidence = evidence
    return collect, records, commands, failure


def test_reused_answers_do_not_unlock_batch(collection):
    ask, records, commands, _ = collection
    # A copied pilot record without the reused marker is still a known pilot ID.
    records["old-0"].pop("reused_937")
    with pytest.raises(ValueError, match="fresh health check"):
        ask(None)
    assert commands == []
    assert len(records) == 160

    records["fresh-0"] = dict(records["old-1"], reused_937=False)
    ask(3)
    assert commands == [("reader",), ("send", ("fresh-1",), 1), ("send", ("fresh-2",), 1)]
    commands.clear()
    ask(3)
    assert commands == []
    ask(None)
    assert commands == [("reader",), ("send", ("fresh-3", "fresh-4"), 3)]


def test_failed_fresh_check_stops_and_stays_closed(collection):
    ask, records, commands, failure = collection
    failure.add("fresh-1")
    with pytest.raises(ValueError, match="health check failed for fresh-1"):
        ask(3)
    assert commands == [("reader",), ("send", ("fresh-0",), 1), ("send", ("fresh-1",), 1)]
    assert records["fresh-1"]["status"] == "ERROR"
    assert "fresh-2" not in records
    commands.clear()
    for limit in (3, None):
        with pytest.raises(ValueError, match="preserve this run and its ledger"):
            ask(limit)
    assert commands == []


def test_budget_cutoff_and_exact_duplicate_detection(tmp_path, monkeypatch):
    from hashlib import sha256
    from decimal import Decimal

    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    from openai_full_950_summary import read_budget

    def make_file(name, raw):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(raw)
        return {"path": name, "sha256": sha256(raw).hexdigest()}

    def pinned(path, digest):
        raw = path.read_bytes()
        assert sha256(raw).hexdigest() == digest
        return raw

    baseline = make_file(
        "reconciliation.json",
        b'{"effective_at":"2026-11-27T21:30:00+08:00","actual_total_usd":48.22,"cap_usd":90}',
    )
    included = b'{"ts":"2026-11-28T12:00:00Z","est_cost_usd":1.04,"outcome":"OK"}\n'
    later = b'{"ts":"2026-12-06T00:00:00Z","est_cost_usd":8.0,"outcome":"OK"}\n'
    prior = make_file("prior.jsonl", included)
    copied = make_file("copy.jsonl", included)
    copied["duplicate_of"] = prior["path"]
    with (tmp_path / copied["path"]).open("ab") as dst:
        dst.write(later)
    run_file = make_file(
        "openai-full-950/ledger/usage.jsonl",
        b'{"ts":"2026-12-05T12:42:03Z","est_cost_usd":0.52,"outcome":"OK"}\n',
    )
    v = SimpleNamespace(read_pinned=pinned, sha=lambda raw: sha256(raw).hexdigest())
    snapshot = {
        "baseline": baseline, "prior_ledgers": [prior, copied], "run_ledger": run_file,
        "prior_through_utc": "2026-12-05T12:21:36Z", "run_through_utc": "2026-12-05T12:42:03Z",
    }
    cap, total, dedup, _, rows = read_budget(v, tmp_path, snapshot)
    assert (cap, total, dedup) == (Decimal(90), Decimal("50.30"), Decimal("49.26"))
    assert rows[0]["est_cost_usd"] == Decimal("0.52")
    copied.update(make_file(copied["path"], included.replace(b"1.04", b"1.05")))
    with pytest.raises(ValueError, match="marked duplicate N5 ledgers differ"):
        read_budget(v, tmp_path, snapshot)


@pytest.mark.parametrize(
    "bad", [dict(model="other-model"), dict(detail="high"), dict(api_s=-1), dict(api_s=None),
            dict(answer="MAYBE"), dict(p_same=0.1)],
)
def test_health_check_applies_scorer_row_validation(collection, bad):
    ask, records, commands, _ = collection
    # A VALID row with a foreign model or bad clock must fail the gate, as the scorer would.
    records["fresh-0"] = dict(records["old-1"], reused_937=False, **bad)
    with pytest.raises(ValueError, match="health check failed for fresh-0"):
        ask(3)
    assert commands == []
    # The same legal SAME answer from the pinned model passes, and so does the cached pilot data.
    p = SimpleNamespace(MODEL="m", DETAIL="low", N5=SimpleNamespace(p_same_of=lambda *a: 0.9))
    v = SimpleNamespace(number=float, probability=float, RAW_LR={"SAME": 1.0}, Answer=lambda *a: a)
    good = dict(model="m", detail="low", answer="SAME", confidence=0.9, api_s=1.0, p_same=0.9)
    assert run.valid_answer(p, v, good) == ("SAME", 0.9, 1.0)
    with pytest.raises(ValueError):
        run.valid_answer(p, v, dict(good, model="other-model"))


def test_second_paid_collection_in_same_evidence_is_refused(collection):
    import fcntl

    ask, _, commands, _ = collection
    with (ask.evidence / ".openai-full-950-collect.lock").open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match="another #950 collection is active"):
            ask(3)
    assert commands == []
