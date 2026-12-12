"""Shared figures and the source records behind them."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FIGURES_DIR = REPO_ROOT / "report" / "figures"
SUMMARY_INPUT = FIGURES_DIR / "hard_case_summary_input.json"
VEGA_RESULTS = REPO_ROOT / "report" / "data" / "e8_vega_results.json"

sys.path.insert(0, str(FIGURES_DIR))
import poster_figures  # noqa: E402

# Issue/PR numbers, decision and experiment ids, arm ids and module codes must not reach readers.
WORK_CODES = re.compile(
    r"#\d{2,}|\bPR\b|\bD\d{2,3}\b|\bE[3-8]\b|\bH\d[a-d]?\b|\bP[12]\b|\bX\d{1,2}\b|\bAO(?:-L)?\b|\bB[12]\b"
    r"|DEANCHOR|laya_t|NO_SEED|\bQ[1-5]\b|\bAC\d\b|\br[12]\b|(?i:\bissue\b)"
)

DATA = json.loads(SUMMARY_INPUT.read_text(encoding="utf-8"))
ARMS = {(d["id"], a["id"]): a for d in DATA["datasets"] for a in d["arms"]}
SOURCES = {s["id"]: s for s in DATA["sources"]}
VEGA = json.loads(VEGA_RESULTS.read_text(encoding="utf-8"))


def table_row(source_id: str, heading: str, first_cell: str) -> list[str]:
    text = (REPO_ROOT / SOURCES[source_id]["path"]).read_text(encoding="utf-8")
    section = text.split(heading, 1)[1]
    for line in section.splitlines():
        cells = [c.strip().strip("*") for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells[0] == first_cell:
            return cells
    raise AssertionError(f"row {first_cell!r} not found under {heading!r} in {source_id}")


def number(cell: str) -> float:
    return float(cell.replace("*", "").replace("%", "").replace(",", ""))


def test_source_hashes_match_committed_records() -> None:
    checked = 0
    for source in DATA["sources"]:
        if "sha256" not in source:
            continue
        actual = hashlib.sha256((REPO_ROOT / source["path"]).read_bytes()).hexdigest()
        assert actual == source["sha256"], f"{source['path']} changed; re-check the transcribed numbers"
        checked += 1
    assert checked == 5


@pytest.mark.parametrize(
    "arm_id,row",
    [("rule", "Baseline 規則"), ("api_simlive", "AOL（GPT，約 4.8 s 延遲）"), ("laya_a", "laya_text"), ("laya_b", "laya_typed")],
)
def test_sixteen_segment_error_split_matches_record(arm_id: str, row: str) -> None:
    cells = table_row("local16", "## 1. 錯誤秒數拆分", row)
    arm = ARMS[("hard16", arm_id)]
    assert (arm["wrong_camera_s"], arm["wrong_person_s"], arm["lost_s"], arm["follow_rate"]) == (
        number(cells[1]), number(cells[3]), number(cells[4]), number(cells[6]))


@pytest.mark.parametrize(
    "arm_id,source,heading,row",
    [
        ("api_attached", "attached", "## 2. 各組合計", "A2"),
        ("api_offline", "takeover", "## 2. 組別合計", "AO（K=3 平均）"),
    ],
)
def test_sixteen_segment_api_totals_match_record(arm_id: str, source: str, heading: str, row: str) -> None:
    cells = table_row(source, heading, row)
    arm = ARMS[("hard16", arm_id)]
    assert (arm["wrong_person_s"], arm["follow_rate"], arm["lost_s"]) == (number(cells[2]), number(cells[3]), number(cells[4]))
    assert arm["wrong_camera_s"] is None, "the record has no wrong-camera split, so it must stay missing"


@pytest.mark.parametrize(
    "arm_id,row",
    [("rule", "Baseline"), ("laya_a", "Baseline + laya_text@L2"), ("laya_b", "Baseline + laya_typed@L2（SELECTED）"),
     ("qwen3b", "Baseline + Qwen 3B@L2"), ("qwen7b", "Baseline + Qwen 7B@L3")],
)
def test_twenty_eight_segment_numbers_match_record(arm_id: str, row: str) -> None:
    cells = table_row("fair28", "## 完整追蹤與切鏡", row)
    arm = ARMS[("fair28", arm_id)]
    assert arm["follow_rate"] == pytest.approx(number(cells[1]) / 100, abs=1e-6)
    assert (arm["wrong_person_s"], arm["wrong_camera_s"], arm["lost_s"]) == (
        number(cells[2]), number(cells[3]), number(cells[4]))


def test_scenario_counts_match_frozen_case_lists() -> None:
    ids = [c["case_id"] for c in json.loads(
        (REPO_ROOT / "configs/evaluation/e3_live_cases_v1.json").read_text(encoding="utf-8"))["cases"]]
    ids += [c["case_id"] for c in json.loads(
        (REPO_ROOT / "configs/evaluation/e3_reappearances_design_v2.json").read_text(encoding="utf-8"))["cases"]]
    by_letter = Counter(case_id.split("-")[1][0] for case_id in ids)
    assert [s["segments"] for s in DATA["scenarios"]] == [by_letter[k] for k in "ABCD"]
    assert len(ids) == DATA["datasets"][0]["segments"] == 16


def test_insight_numbers_match_records() -> None:
    values = DATA["insight_numbers"]
    local = (REPO_ROOT / SOURCES["local16"]["path"]).read_text(encoding="utf-8")
    assert f"（{values['laya_a_extra_wrong_camera_share']:.0%}）" in local
    assert f"（{values['laya_b_extra_wrong_camera_share']:.0%}）" in local
    takeover = (REPO_ROOT / SOURCES["takeover"]["path"]).read_text(encoding="utf-8")
    assert f"{values['api_simlive_total_calls']} 次呼叫中 **{values['api_simlive_expired_calls']} 次" in takeover
    assert "4784／10524 ms" in takeover and values["api_simlive_latency_p50_s"] == 4.8
    formal = json.loads((FIGURES_DIR / "e6_formal_input.json").read_text(encoding="utf-8"))
    approx = formal["latency_breakdown"]["aol_zero_latency_approx"]
    assert approx["is_approximation"] is True
    assert values["api_simlive_zero_latency_follow_rate_approx"] == approx["api_aol_zero_latency_correct_rate"]
    extra = ARMS[("fair28", "laya_b")]["wrong_camera_s"] - ARMS[("fair28", "rule")]["wrong_camera_s"]
    assert values["laya_b_immediate_extra_wrong_camera_s"] == pytest.approx(extra)


@pytest.mark.parametrize("where", ["figures"])
def test_reader_facing_text_has_no_work_codes(where: str) -> None:
    with matplotlib.rc_context(poster_figures._rc()):
        strings = []
        for vega in (None, poster_figures.load_vega(VEGA_RESULTS)):
            canvases = poster_figures.build_canvases(DATA, vega)
            strings += [s for canvas in canvases.values() for s in canvas.strings]
            for canvas in canvases.values():
                matplotlib.pyplot.close(canvas.fig)
    hits = {m.group(0) for s in strings for m in WORK_CODES.finditer(s)}
    assert not hits, f"{where} shows internal codes: {sorted(hits)}"


def test_work_code_pattern_catches_codes_and_allows_product_names() -> None:
    for code in ("#734", "PR", "D424", "E6", "H8a", "P2", "X12", "AO-L", "B1", "laya_typed", "Q5", "r2", "issue"):
        assert WORK_CODES.search(f"見 {code} 紀錄"), code
    for name in ("Qwen2.5-VL 3B／7B", "RT-DETR", "SHA-256", "2D／3D", "gpt-6.1-terra", "A1", "QR", "Laya 文字版 B", "p95",
                 "Vega 0.8B", "NVIDIA L4"):
        assert not WORK_CODES.search(name), name


def _vega_file(tmp_path: Path, mutate=None) -> Path:
    """A copy of the committed result file, optionally broken by ``mutate``."""
    payload = json.loads(VEGA_RESULTS.read_text(encoding="utf-8"))
    if mutate:
        mutate(payload)
    path = tmp_path / "e8_vega_results.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def test_vega_row_stays_pending_without_a_result_file(tmp_path: Path) -> None:
    paths, meta = poster_figures.build_all(SUMMARY_INPUT, tmp_path / "out", tmp_path / "absent.json", raster=True)
    assert meta["vega_status"] == "PENDING"
    assert {p.name for p in paths} == {f"{stem}.{ext}" for stem in poster_figures.FIGURE_STEMS for ext in ("svg", "png", "jpg")}
    for path in paths:
        head = path.read_bytes()[:8]
        if path.suffix == ".jpg":
            assert head.startswith(b"\xff\xd8\xff")
        elif path.suffix == ".png":
            assert head == b"\x89PNG\r\n\x1a\n"
        else:
            assert b"<?xml" in head or b"<svg" in path.read_bytes()[:400]


def test_pending_status_in_the_result_file_keeps_the_row_pending(tmp_path: Path) -> None:
    assert poster_figures.load_vega(_vega_file(tmp_path, lambda d: d.__setitem__("status", "PENDING"))) is None


def test_committed_vega_results_fill_the_chart(tmp_path: Path) -> None:
    block = poster_figures.load_vega(VEGA_RESULTS)
    assert block is not None
    assert [a["id"] for a in block["arms"]] == ["B1_same_time", "VEGA", "QWEN7B", "OAI"]
    for arm in block["arms"][:2]:
        for metric in ("follow_rate", "wrong_person_s", "wrong_camera_s", "lost_s"):
            assert arm[metric] == VEGA["groups"][arm["id"]][metric]
    for arm in block["arms"][2:]:
        m = VEGA["e8b"]["groups"][arm["id"]]["p2"]["model_1hz"]
        assert arm["follow_rate"] == m["follow_rate"] and arm["lost_s"] == m["lost_s"]
        assert arm["wrong_camera_s"] == m["wrong_camera_s"]
        assert arm["wrong_person_s"] == m["wrong_person_only_s"] + m["wrong_camera_s"]
    assert block["arms"][3]["id"] == "OAI" and "假設即時" in block["arms"][3]["label"]
    assert block["state_text"] == "（測試後停止）"
    assert "其中 3 段" in block["title"] and "120 秒" in block["note"]
    _, meta = poster_figures.build_all(SUMMARY_INPUT, tmp_path / "out", VEGA_RESULTS)
    assert meta["vega_status"] == "AVAILABLE"  # chart row filled; the result file itself says COMPLETE
    if meta["reference_font_installed"]:
        assert meta["layout_problems"] == {}


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.__setitem__("schema", "e8_vega_results_v1"),
        lambda d: d.__setitem__("status", "AVAILABLE"),
        lambda d: d["groups"].pop("VEGA"),
        lambda d: d.pop("final_run"),
        lambda d: d.__setitem__("segments", []),
        lambda d: d["groups"]["VEGA"].__setitem__("follow_rate", 20.0),
        lambda d: d["groups"]["VEGA"].__setitem__("wrong_camera_s", 500.0),
        lambda d: d["groups"]["VEGA"].__setitem__("lost_s", 3.0),  # disagrees with the final run
    ],
)
def test_malformed_vega_file_is_an_error_not_pending(tmp_path: Path, mutate) -> None:
    with pytest.raises(ValueError):
        poster_figures.load_vega(_vega_file(tmp_path, mutate))


def test_figures_have_no_overflow_or_overlap() -> None:
    if poster_figures.REFERENCE_FONT not in poster_figures.installed_fonts():
        pytest.skip("layout is verified with the reference CJK font only")
    with matplotlib.rc_context(poster_figures._rc()):
        for vega in (None, poster_figures.load_vega(VEGA_RESULTS)):
            for stem, canvas in poster_figures.build_canvases(DATA, vega).items():
                problems = canvas.violations()
                matplotlib.pyplot.close(canvas.fig)
                assert problems == [], f"{stem}: {problems}"


@pytest.mark.parametrize("field", ["follow_rate", "wrong_camera_s", "lost_s", "wrong_person_only_s"])
def test_e8b_rule_baseline_must_match_b1_same_time(tmp_path: Path, field: str) -> None:
    """Every E8b group scores its 1 Hz rule baseline at the same time points as B1_same_time; any mismatch is refused."""
    def bump(d):
        d["e8b"]["groups"]["QWEN7B"]["p2"]["b1_1hz"][field] += 1
    with pytest.raises(ValueError, match="rule baseline"):
        poster_figures.load_vega(_vega_file(tmp_path, bump))
