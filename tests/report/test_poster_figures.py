"""Reader-facing poster/slide figures: numbers trace to committed records, no work codes, clean layout."""

from __future__ import annotations

import hashlib
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FIGURES_DIR = REPO_ROOT / "report" / "figures"
DECK_DIR = REPO_ROOT / "report" / "slides" / "slides" / "amidst-q1q5"
POSTER_HTML = REPO_ROOT / "report" / "poster" / "poster_a1.html"
SCREENSHOT_DIR = POSTER_HTML.parent / "screenshots"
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


def poster_text() -> str:
    raw = POSTER_HTML.read_text(encoding="utf-8")
    alts = re.findall(r'alt="([^"]*)"', raw)
    body = re.sub(r"<(style|script)\b.*?</\1>", " ", raw, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", body) + " " + " ".join(alts))


def deck_strings() -> list[str]:
    found: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, str):
            found.append(node.replace("**", ""))
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key not in ("figure", "layout", "tone"):
                    walk(value)

    walk(json.loads((DECK_DIR / "content.json").read_text(encoding="utf-8")))
    return found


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
    [("rule", "B1 規則"), ("api_simlive", "AOL（GPT，約 4.8 s 延遲）"), ("laya_a", "laya_text"), ("laya_b", "laya_typed")],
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
    [("rule", "B1"), ("laya_a", "B1 + laya_text@L2"), ("laya_b", "B1 + laya_typed@L2（SELECTED）"),
     ("qwen3b", "B1 + Qwen 3B@L2"), ("qwen7b", "B1 + Qwen 7B@L3")],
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


@pytest.mark.parametrize("where", ["poster", "slides"])
def test_poster_and_slides_quote_the_summary_numbers(where: str) -> None:
    text = poster_text() if where == "poster" else " ".join(deck_strings())
    values = DATA["insight_numbers"]
    expected = [
        f"{ARMS[('hard16', 'rule')]['follow_rate']:.1%}",
        "探索性",
        "身分",
    ]
    if where == "poster":
        # the approved poster conclusion: attach / takeover / real-latency numbers and the "not verified" labels
        expected += [
            f"{ARMS[('fair28', 'rule')]['follow_rate']:.1%}",
            "未驗證",
            "貢獻與展望",
            "實驗發現",
            "數位孿生",
            "未接真實場域",
        ]
        assert 'content="UNCONFIRMED"' in POSTER_HTML.read_text(encoding="utf-8")
    else:
        expected += [
            "這個題目設計下，本機模型輸給規則",
            "尚未全部實作",
            "尚未實作",
            "改良後仍未證實優於現有規則",
            f"{ARMS[('hard16', 'api_simlive')]['lost_s']} 秒",
            f"{ARMS[('fair28', 'qwen3b')]['lost_s']} 秒",
            f"{values['api_simlive_zero_latency_follow_rate_approx']:.1%}",
            f"{values['laya_b_immediate_extra_wrong_camera_s']:.0f} 秒",
            "近似值",
        ]
    for token in expected:
        assert token in text, f"{where} is missing {token!r}"
    for forbidden in ("不可能優於規則", "laya 不行", "可重現", "視覺判斷錯誤", "三組都最高", "均最高"):
        assert forbidden not in text


def test_conclusions_are_narrative_paragraphs() -> None:
    poster = POSTER_HTML.read_text(encoding="utf-8")
    block = re.search(r'<section class="card grow conclusion">(.*?)</section>', poster, flags=re.S).group(1)
    # poster conclusion: findings / contribution / outlook, plain text (no bold, no numbering)
    assert [h for h in re.findall(r"<h3>([^<]*)</h3>", block)] == ["實驗發現", "貢獻與展望"]
    assert "<strong>" not in block and "<b>" not in block and "＿" not in block
    for title in re.findall(r"<h1>([^<]*)</h1>", poster):
        assert title == "Agent AI 驅動之智慧監控數位孿生系統" and "Amidst" not in title
    page = json.loads((DECK_DIR / "content.json").read_text(encoding="utf-8"))["pages"][-1]
    assert page["kicker"] == "結論與限制" and page["layout"] == "narrative"
    assert len(page["paragraphs"]) >= 3
    for paragraph in page["paragraphs"]:
        assert paragraph.count("**") >= 2 and paragraph.count("**") % 2 == 0


def test_poster_screenshots_are_small_and_bound_to_their_sources() -> None:
    manifest = json.loads((SCREENSHOT_DIR / "manifest.json").read_text(encoding="utf-8"))
    poster = POSTER_HTML.read_text(encoding="utf-8")
    assert re.fullmatch(r"[0-9a-f]{40}", manifest["demo_commit"]) and manifest["identity_status"] == "UNCONFIRMED"
    assert len(manifest["panels"]) == 4
    for panel in manifest["panels"]:
        image = SCREENSHOT_DIR / panel["file"]
        assert f'src="screenshots/{panel["file"]}"' in poster
        assert image.stat().st_size < 300_000
        assert hashlib.sha256(image.read_bytes()).hexdigest() == panel["sha256"]
        for source in panel["sources"]:
            assert source["path"].startswith("local/evidence/") and re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
    # captured read-only with the rule parser and the rule tracker: no model mode was requested
    assert not any(mode in request for request in manifest["api_requests"] for mode in (" API", " LOCAL", "AGENT"))


@pytest.mark.parametrize("where", ["poster", "slides", "figures"])
def test_reader_facing_text_has_no_work_codes(where: str) -> None:
    if where == "poster":
        strings = [poster_text()]
    elif where == "slides":
        strings = deck_strings()
    else:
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


@pytest.mark.parametrize("where", ["slides"])  # the poster dropped its detail footnote (user, 2026-11-30)
def test_poster_and_slides_quote_the_vision_patrol_results(where: str) -> None:
    """Every vision-patrol number shown to readers is read here from the committed result file."""
    text = poster_text() if where == "poster" else " ".join(deck_strings())
    text = text.replace("／", "/").replace(" / ", "/")
    run = VEGA[VEGA["final_run"]]
    rounds = run["stop_rule"]["counts"]
    choice = run["choice_quality_open_loop"]
    vega, rule = run["groups"]["VEGA"], run["groups"]["B1_same_time"]
    latency = VEGA["latency"]
    expected = [f"{choice['vega_choice_hits']}/{choice['rounds_2plus']}"]
    if where == "poster":
        # the poster conclusion gives Vega's follow rate next to the other picture readers (D448);
        # the detailed numbers live in the comparison chart and in the deck
        assert VEGA["stop_rule"] == "STOP"
        expected = [f"Vega 跟對 {vega['follow_rate'] * 100:.1f}%"]
    else:
        expected += [
            f"{choice['uniform_random_expected_hits']}",
            f"{latency['end_to_end_warm_p95_s']:.3f} 秒",
            "停止規則",
            "輸入設計下不能",
            "起始框",
            "沒有量到",
            f"{rounds['abstain']}/{rounds['rounds_2plus']}",
            f"{vega['correct_samples']}/{vega['visible_samples']}",
            f"{rule['correct_samples']}/{rule['visible_samples']}",
            f"週期 {latency['candidate_period_s']} 秒",
        ]
    for token in expected:
        assert token in text, f"{where} is missing {token!r}"
    for stale in ("進行中", "實驗中", "結果待補"):
        assert stale not in text.replace("這部分進行中", ""), f"{where} still says {stale!r}"  # the outlook's own work in progress
    assert VEGA["stop_rule"] == "STOP" and run["categories_1hz_total"]["CORRECT"] == 0


@pytest.mark.parametrize("where", ["slides"])  # the poster dropped its detail footnote (user, 2026-11-30)
def test_poster_and_slides_quote_the_e8b_results(where: str) -> None:
    """The E8b sentences (picture readers choosing every second vs the rule) are read from the committed result file, in plain
    text: local readers below the rule, the cloud reader's hit count, its follow rate as an on-time upper bound, its latency."""
    text = poster_text() if where == "poster" else " ".join(deck_strings())
    text = text.replace("／", "/").replace(" / ", "/")
    groups = VEGA["e8b"]["groups"]
    oai, qwen = groups["OAI"], groups["QWEN7B"]
    assert oai["verdict"] == "USABLE" and qwen["verdict"] == "NOT_USABLE"
    rule = oai["p2"]["b1_1hz"]["follow_rate"]
    assert rule == qwen["p2"]["b1_1hz"]["follow_rate"] == VEGA["groups"]["B1_same_time"]["follow_rate"]
    assert oai["secondary"]["api_s_p95"] > 1 and oai["expansion"]["end_to_end_p95_s"] > 1
    for token in (f"{oai['p1']['hits']}/{oai['p1']['rounds_2plus']}", f"{qwen['p2']['model_1hz']['follow_rate'] * 100:.1f}%",
                  f"{oai['p2']['model_1hz']['follow_rate'] * 100:.1f}%", f"{rule * 100:.1f}%",
                  f"{VEGA['groups']['VEGA']['follow_rate'] * 100:.1f}%", "p95 約 5 秒", "未驗證"):
        assert token in text, f"{where} is missing {token!r}"
    start = text.index("RT-DETR 框")
    sentence = text[start:text.index("未驗證", start)]
    assert "**" not in sentence and "<strong>" not in sentence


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


def test_slide_assets_are_exact_copies_of_the_shared_figures(tmp_path: Path) -> None:
    sys.path.insert(0, str(REPO_ROOT / "report" / "slides"))
    import build_print

    content = build_print.load_content()
    names = build_print.figure_names(content)
    assert names
    build_print.sync_assets(content, tmp_path)
    for name in names:
        assert (tmp_path / name).read_bytes() == (FIGURES_DIR / name).read_bytes(), name


def test_printable_deck_is_generated_from_content(tmp_path: Path, monkeypatch) -> None:
    sys.path.insert(0, str(REPO_ROOT / "report" / "slides"))
    import build_print

    assets = tmp_path / "slides" / DECK_DIR.name / "assets"
    assets.mkdir(parents=True)
    content = build_print.load_content()
    static = {"deck.css"} | {p["screenshot"] for p in content["pages"] if p.get("screenshot")}
    for name in static:
        (assets / name).symlink_to(DECK_DIR / "assets" / name)
    target = tmp_path / "slides_print.html"
    monkeypatch.setattr(build_print, "ASSETS_DIR", assets)
    monkeypatch.setattr(build_print, "PRINT_HTML", target)

    assert build_print.main([]) == 0
    rendered = target.read_text(encoding="utf-8")
    assert rendered.count("<section ") == len(content["pages"])
    assert all(f"<h1 class=\"am-title\">{html.escape(p['title'])}</h1>" in rendered for p in content["pages"])
    images = re.findall(r'<img src="([^"]+)"', rendered)
    assert set(images) == {f"slides/{DECK_DIR.name}/assets/{name}" for name in set(build_print.figure_names(content)) | (static - {"deck.css"})}
    assert all((tmp_path / html.unescape(url)).is_file() for url in images)
    assert f'href="slides/{DECK_DIR.name}/assets/deck.css"' in rendered
    assert (assets / "deck.css").is_file()


@pytest.mark.parametrize("field", ["follow_rate", "wrong_camera_s", "lost_s", "wrong_person_only_s"])
def test_e8b_rule_baseline_must_match_b1_same_time(tmp_path: Path, field: str) -> None:
    """Every E8b group scores its 1 Hz rule baseline at the same time points as B1_same_time; any mismatch is refused."""
    def bump(d):
        d["e8b"]["groups"]["QWEN7B"]["p2"]["b1_1hz"][field] += 1
    with pytest.raises(ValueError, match="rule baseline"):
        poster_figures.load_vega(_vega_file(tmp_path, bump))


@pytest.mark.parametrize("where", ["slides"])  # the poster dropped its detail footnote (user, 2026-11-30)
def test_e8b_on_time_assumption_and_open_question_stay_together(where: str) -> None:
    """The cloud reader's follow rate is quoted with its on-time assumption and the still-open comparison in one sentence;
    the Qwen follow rate is marked as already assuming on-time answers."""
    if where == "poster":  # one HTML block element at a time, so a sentence never spans two paragraphs
        raw = re.sub(r"<(style|script)\b.*?</\1>", " ", POSTER_HTML.read_text(encoding="utf-8"), flags=re.S)
        fields = [html.unescape(re.sub(r"<[^>]+>", "", block)) for block in re.split(r"</?(?:p|li|h\d|div|figcaption)\b[^>]*>", raw)]
    else:
        fields = list(deck_strings())
    groups = VEGA["e8b"]["groups"]
    oai_rate = f"{groups['OAI']['p2']['model_1hz']['follow_rate'] * 100:.1f}%"
    qwen_rate = f"{groups['QWEN7B']['p2']['model_1hz']['follow_rate'] * 100:.1f}%"
    sentences = []
    for text in fields:  # one field at a time, so a sentence never spans two slide fields
        at = text.find(oai_rate)
        while at >= 0:
            start = max(text.rfind(mark, 0, at) for mark in ("。", "；"))
            ends = [i for i in (text.find(mark, at) for mark in ("。", "；")) if i >= 0]
            sentences.append(text[start + 1:min(ends) if ends else len(text)])
            at = text.find(oai_rate, at + 1)
    assert sentences, f"{where} never quotes {oai_rate}"
    for sentence in sentences:
        assert "即時" in sentence and "p95 約 5 秒" in sentence, sentence
        assert re.search(r"能否勝過規則(仍)?未驗證", sentence), sentence
    assert any(f"假設即時仍只 {qwen_rate}" in text for text in fields)
    block = poster_figures.load_vega(VEGA_RESULTS)
    assert all("假設即時" in a["label"] for a in block["arms"] if a["id"] in ("QWEN7B", "OAI"))
