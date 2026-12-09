"""Synthetic coverage for the T3 tracer and frozen source preflight."""
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "evaluation"))

import tracker_vega_dt_diagnosis as t3  # noqa: E402


@dataclass(frozen=True)
class Anchor:
    tick: int
    xy: tuple[float, float]


TICK = 12
OBSERVATIONS = [
    {"xy": (distance, 0.0), "members": [{"camera_id": "SYN_CAM", "detection_id": f"D{i}"}]}
    for i, distance in enumerate((1.0, 2.0, 3.0), start=1)
]


class BaseTracker:
    def __init__(self, anchor, *, stack=False):
        self.anchor = anchor
        self.tracks = [
            SimpleNamespace(tid="other", mu=(5.0, 0.0), color="other"),
            SimpleNamespace(tid="target", mu=(1.0, 0.0), color="target"),
        ]
        self.target = "target"
        self.p = {"dt_s": 0.25}
        self.arrived = {TICK: {("SYN_CAM:D1",): 3.0}}
        self.temp = {TICK: {("SYN_CAM:D1",): 9.0, ("SYN_CAM:D2",): 4.0}}
        self.hops = {"synthetic": 1}
        self.spec = {"alpha": 0.75}
        self.exclusive = False
        self.lspec = {"stack": stack}
        self.result = {"p_assign": [[0.1, 0.1, 0.1], [0.2, 0.3, 0.1]]}

    def _belief_step(self, tick, obs):
        assert tick == TICK and obs is OBSERVATIONS
        self.tracks[1].mu = (99.0, 0.0)
        self.arrived[tick][("SYN_CAM:D1",)] = 99.0
        self.anchor = Anchor(tick, (99.0, 0.0))
        return self.result, True, False


class TracedTracker(t3.TraceMixin, BaseTracker):
    pass


@pytest.fixture(autouse=True)
def synthetic_predictions(monkeypatch):
    monkeypatch.setattr(t3.n1, "predict", lambda track, params: (track.mu, "cov", 0.5))


def test_dt_shadow_uses_prior_belief_and_replacement_evidence(monkeypatch):
    initial_anchor = Anchor(10, (0.0, 0.0))
    transitions = []

    def transition(hops, anchor, candidate, dt_s):
        assert hops == {"synthetic": 1}
        assert anchor == initial_anchor and candidate.tick == TICK
        assert dt_s == 0.25
        transitions.append(candidate.xy)
        return 0.5 if candidate.xy == anchor.xy else 0.25

    shadow_calls = []

    def shadow(predictions, observations, params, target_index, evidence, alpha, *, exclusive):
        assert observations is OBSERVATIONS and params == {"dt_s": 0.25}
        assert target_index == 1 and alpha == 0.75 and exclusive is False
        assert predictions == [
            {"mu": (5.0, 0.0), "P": "cov", "q": 0.5, "color": "other"},
            {"mu": (1.0, 0.0), "P": "cov", "q": 0.5, "color": "target"},
        ]
        shadow_calls.append(evidence)
        return {"p_assign": [[0.1, 0.1, 0.1], [0.5, 0.3, 0.1]]}

    monkeypatch.setattr(t3.n3, "association_lr", shadow)
    tracker = TracedTracker(
        initial_anchor, transition=transition, make_anchor=lambda tick, obs: Anchor(tick, obs["xy"])
    )

    actual, had, acquired = tracker._belief_step(TICK, OBSERVATIONS)

    assert actual is tracker.result and had is True and acquired is False
    assert tracker.tracks[1].mu == (99.0, 0.0)
    assert tracker.arrived[TICK][("SYN_CAM:D1",)] == 99.0
    assert shadow_calls == [{0: 3.0, 1: 4.0, 2: 1.0}]
    assert transitions == [(1.0, 0.0), (0.0, 0.0), (2.0, 0.0), (0.0, 0.0), (3.0, 0.0), (0.0, 0.0)]
    trace = tracker.last_trace
    assert trace["anchor_in"] == {"tick": 10, "xy": (0.0, 0.0)}
    assert trace["anchor_out"] == {"tick": TICK, "xy": (99.0, 0.0)}
    assert trace["acquire"] is False
    scores = trace["candidate_scores"]
    assert [score["members"] for score in scores] == [
        ["SYN_CAM:D1"], ["SYN_CAM:D2"], ["SYN_CAM:D3"],
    ]
    assert [score["lr_source"] for score in scores] == ["answer", "reid", "neutral"]
    assert [score["weight"] for score in scores] == [0.25] * 3
    assert [score["topology_weight"] for score in scores] == [0.5] * 3
    assert [score["lr_times_weight"] for score in scores] == [0.75, 1.0, 0.25]
    assert [score["p_assign"] for score in scores] == [0.2, 0.3, 0.1]
    assert [score["p_without_current_dt"] for score in scores] == [0.5, 0.3, 0.1]
    assert [score["distance_m"] for score in scores] == [1.0, 2.0, 3.0]
    assert [score["elapsed_s"] for score in scores] == [0.5] * 3


def test_neutral_shadow_reuses_base_result(monkeypatch):
    def unexpected_shadow(*args, **kwargs):
        pytest.fail("Neutral weights should reuse the base association")

    monkeypatch.setattr(t3.n3, "association_lr", unexpected_shadow)
    tracker = TracedTracker(None)

    actual, _, _ = tracker._belief_step(TICK, OBSERVATIONS)

    assert tracker.last_trace["anchor_in"] is None
    scores = tracker.last_trace["candidate_scores"]
    assert [score["weight"] for score in scores] == [1.0] * 3
    assert [score["p_without_current_dt"] for score in scores] == actual["p_assign"][1]
    assert [score["distance_m"] for score in scores] == [None] * 3


def test_trace_rejects_stacked_evidence():
    with pytest.raises(ValueError, match="LR replacement"):
        TracedTracker(None, stack=True)


@pytest.fixture
def pins(tmp_path, monkeypatch):
    vega_script = b"provider = 'synthetic-vega'\n"
    openai_script = b"provider = 'synthetic-openai'\n"
    answers = b'{"synthetic": true}\n'
    vega = {
        "segments": 0,
        "ticks": 0,
        "families": [],
        "code_sha256": {t3.VEGA_SCRIPT: t3.sha(vega_script)},
        "inputs": {"answers": {"sha256": t3.sha(answers)}},
    }
    openai = {"inputs_sha256": {t3.OPENAI_SCRIPT: t3.sha(openai_script)}}
    vega_summary = json.dumps(vega).encode()
    openai_summary = json.dumps(openai).encode()
    monkeypatch.setattr(t3, "VEGA_SUMMARY_SHA", t3.sha(vega_summary))
    monkeypatch.setattr(t3, "OPENAI_SUMMARY_SHA", t3.sha(openai_summary))
    for path, raw in {
        t3.VEGA_SUMMARY: vega_summary,
        t3.OPENAI_SUMMARY: openai_summary,
        t3.VEGA_SCRIPT: vega_script,
        t3.OPENAI_SCRIPT: openai_script,
        t3.VEGA_ANSWERS: answers,
    }.items():
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
    return tmp_path, (vega, openai, vega_script, openai_script, answers)


def test_load_all_frozen_sources_from_standalone_directory(pins):
    directory, expected = pins
    assert t3.load_frozen_sources(directory) == expected


def test_cli_passes_verified_modules_and_answers_to_replay(pins, monkeypatch):
    directory, expected = pins
    evidence = directory / "no-real-evidence"
    out = directory / "output.json"
    monkeypatch.setattr(sys, "argv", [
        "tracker_vega_dt_diagnosis.py", "--pins", str(directory),
        "--evidence-root", str(evidence), "--out", str(out),
    ])
    vega_name = Path(t3.VEGA_SCRIPT).stem
    openai_name = Path(t3.OPENAI_SCRIPT).stem
    for name in (vega_name, openai_name):
        monkeypatch.setitem(sys.modules, name, ModuleType(name))
    inputs = {"cases": {}, "ticks": {}}
    reid_scores = object()
    monkeypatch.setattr(t3.n1, "Pack", lambda path: path)
    monkeypatch.setattr(t3.n1, "load", lambda pack: inputs)
    monkeypatch.setattr(t3, "replay_reid", lambda vega, root: reid_scores)

    class SyntheticReplayReached(Exception):
        pass

    def stop_at_replay(vega, frozen, raw_answers, root, inp, reid):
        assert vega is sys.modules[vega_name] and vega.provider == "synthetic-vega"
        assert sys.modules[openai_name].provider == "synthetic-openai"
        assert vega.__file__ == str(t3.ROOT / t3.VEGA_SCRIPT)
        assert frozen == expected[0] and raw_answers == expected[4]
        assert root == evidence and inp is inputs and reid is reid_scores
        raise SyntheticReplayReached

    monkeypatch.setattr(t3, "vega_replay", stop_at_replay)
    with pytest.raises(SyntheticReplayReached):
        t3.main()
    assert not out.exists()


@pytest.mark.parametrize(
    ("commit", "path"),
    [
        (t3.VEGA, t3.VEGA_SUMMARY),
        (t3.OPENAI, t3.OPENAI_SUMMARY),
        (t3.VEGA, t3.VEGA_SCRIPT),
        (t3.OPENAI, t3.OPENAI_SCRIPT),
        (t3.VEGA, t3.VEGA_ANSWERS),
    ],
)
def test_cli_rejects_changed_pin_before_loading_code_or_evidence(pins, monkeypatch, commit, path):
    directory, _ = pins
    (directory / path).write_bytes(b"changed source bytes")
    out = directory / "output.json"
    monkeypatch.setattr(sys, "argv", [
        "tracker_vega_dt_diagnosis.py", "--pins", str(directory),
        "--evidence-root", str(directory / "no-evidence"), "--out", str(out),
    ])

    def unexpected(*args, **kwargs):
        pytest.fail("Changed source passed the frozen preflight")

    monkeypatch.setattr(t3, "frozen_module", unexpected)
    monkeypatch.setattr(t3.n1, "load", unexpected)
    with pytest.raises(ValueError) as error:
        t3.main()
    assert str(error.value) == f"{commit}:{path} differs from the frozen receipt"
    assert not out.exists()


def test_missing_pin_names_exact_source(tmp_path):
    with pytest.raises(FileNotFoundError) as error:
        t3.pinned_bytes(tmp_path, t3.OPENAI, t3.OPENAI_SCRIPT, t3.sha(b"synthetic script"))
    assert str(error.value) == (
        f"Missing frozen input {t3.OPENAI}:{t3.OPENAI_SCRIPT} under --pins {tmp_path}"
    )
