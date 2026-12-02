"""Focused tests for Track C (#734 / #730) report/ skeleton and figure pipeline."""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = REPO_ROOT / "report"
FIGURES_DIR = REPORT_DIR / "figures"
SLIDES_DIR = REPORT_DIR / "slides"
POSTER_DIR = REPORT_DIR / "poster"
DATA_DIR = REPORT_DIR / "data"
BUILD_SCRIPT = FIGURES_DIR / "build_figures.py"

EXPECTED_FIGURE_STEMS = (
    "fig1_e3_e5_summary",
    "fig2_five_way_comparison",
    "fig3_latency_breakdown",
)

DATAPACK_MANIFEST_SHA256 = "4eee05ba92ac954d4916f3000bd0d7c011297a75253ffe860605e74bca881b98"
E6_FORMAL_INPUT = FIGURES_DIR / "e6_formal_input.json"
FIG8_STEM = "fig8_e6_formal_results"
POSTER_FIGURE_STEMS = (
    "fig9_system_architecture",
    "fig10_decision_flow",
    "fig11_scenario_types",
    "fig12_hard_case_summary",
)


def test_report_directory_structure() -> None:
    expected_paths = [
        REPORT_DIR / "README.md",
        REPORT_DIR / "README_讀者版.md",
        POSTER_DIR / "poster_a1.html",
        POSTER_DIR / "poster_a1.pdf",
        POSTER_DIR / "README.md",
        SLIDES_DIR / "package.json",
        SLIDES_DIR / "README.md",
        SLIDES_DIR / "amidst_q1q5_slides.pdf",
        SLIDES_DIR / "slides" / "amidst-q1q5" / "index.tsx",
        FIGURES_DIR / "FIGURES.md",
        BUILD_SCRIPT,
        E6_FORMAL_INPUT,
        DATA_DIR / "e6_formal_results.csv",
        DATA_DIR / "e7_laya_results.csv",
        DATA_DIR / "e8_r1_results.csv",
        DATA_DIR / "costs.csv",
        FIGURES_DIR / "poster_figures.py",
        FIGURES_DIR / "hard_case_summary_input.json",
        SLIDES_DIR / "build_print.py",
        SLIDES_DIR / "slides" / "amidst-q1q5" / "content.json",
        SLIDES_DIR / "slides" / "amidst-q1q5" / "assets" / "deck.css",
    ]
    for path in expected_paths:
        assert path.is_file(), f"Missing required report file: {path}"


def test_slides_package_json_pins_open_slide_cli_exact_version() -> None:
    pkg = json.loads((SLIDES_DIR / "package.json").read_text(encoding="utf-8"))
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    assert "@open-slide/cli" in deps, "@open-slide/cli must be declared in package.json"
    version = deps["@open-slide/cli"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), (
        f"@open-slide/cli must be pinned to an exact semver (no ^, ~, *, latest); got {version!r}"
    )

    scripts = pkg.get("scripts", {})
    assert "build_print.py --pdf" in scripts["export:pdf"]
    # @open-slide/core 2.0.0 has no export subcommand
    assert not any("open-slide export" in command for command in scripts.values())


def test_slides_have_speaker_notes_transitions_and_reveals() -> None:
    deck_dir = SLIDES_DIR / "slides" / "amidst-q1q5"
    deck_src = (deck_dir / "index.tsx").read_text(encoding="utf-8")
    content = json.loads((deck_dir / "content.json").read_text(encoding="utf-8"))

    # Storyline: question -> architecture -> decision flow -> design -> results -> conclusions
    kickers = [page["kicker"] for page in content["pages"]]
    wanted = ["問題", "系統架構", "決策流程", "實驗設計", "結果", "結論與限制"]
    assert [k for k in kickers if k in wanted] == wanted
    for page in content["pages"]:
        assert page.get("notes", "").strip(), f"slide {page['kicker']} is missing speaker notes"

    # open-slide 2.0.0 module shape: default Page[], index-aligned notes, WAAPI SlideTransition, Steps/Step
    assert "export default pagesData.map(makePage)" in deck_src
    assert "export const notes: (string | undefined)[]" in deck_src
    assert re.search(r"export const transition: SlideTransition = \{\s*duration: \d+,\s*enter: \{\s*keyframes:", deck_src)
    assert "<Steps>" in deck_src and "<Step " in deck_src, "Deck must use progressive reveal (<Steps>/<Step>)"
    for page in content["pages"]:
        if page.get("figure"):
            assert f"from './assets/{page['figure']}'" in deck_src, f"deck must import {page['figure']}"


def test_poster_is_a1_portrait_and_shares_figures() -> None:
    poster_html = (POSTER_DIR / "poster_a1.html").read_text(encoding="utf-8")
    assert "@page" in poster_html
    assert "594mm 841mm" in poster_html, "Poster must target A1 portrait (594mm 841mm)"
    for stem in POSTER_FIGURE_STEMS:
        assert f"../figures/{stem}.svg" in poster_html, f"Poster must reference ../figures/{stem}.svg"
    assert poster_html.count('<div class="frame">QR</div>') == 2
    assert "展示影片" in poster_html and "GitHub" in poster_html
    assert poster_html.count('<div class="column">') == 2
    assert poster_html.count("<section class=\"card") == 6, "three blocks on the left, three on the right"
    assert "UNCONFIRMED" in poster_html


@pytest.fixture
def sample_input() -> dict:
    return {
        "schema_version": "unified_analysis_v1",
        "datapack_manifest_sha256": "a" * 64,
        "identity_status": "UNCONFIRMED",
        "hardware_provenance": {},
        "sources": [],
        "five_way_comparison": {"entries": [
            {"party_id": "b1_rule", "status": "AVAILABLE", "metrics": {"correct_rate": 0.6}},
            {"party_id": "api_aol", "status": "PLACEHOLDER", "metrics": {}},
        ]},
        "latency_breakdown": {
            "per_model_latency_ms": [{"party_id": "api_aol", "p50_ms": None, "p95_ms": None}],
            "aol_zero_latency_approx": {},
        },
        "e6_verdict": {"status": "PLACEHOLDER"},
    }


def test_build_figures_runs_headlessly_on_sample_input(tmp_path: Path, sample_input: dict) -> None:
    source = tmp_path / "sample.json"
    source.write_text(json.dumps(sample_input), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(BUILD_SCRIPT), "--input", str(source), "--out-dir", str(tmp_path), "--raster"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"build_figures.py failed: {proc.stderr}\n{proc.stdout}"

    manifest_path = tmp_path / "manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "unified_analysis_v1"
    assert manifest["identity_status"] == "UNCONFIRMED"
    assert manifest["datapack_manifest_sha256"] == sample_input["datapack_manifest_sha256"]
    assert {item["format"] for item in manifest["figures"]} == {"svg", "png", "jpg"}

    for stem in EXPECTED_FIGURE_STEMS:
        svg_file = tmp_path / f"{stem}.svg"
        png_file = tmp_path / f"{stem}.png"
        assert svg_file.is_file() and svg_file.stat().st_size > 1000
        assert png_file.is_file() and png_file.stat().st_size > 1000
        assert "<svg" in svg_file.read_text(encoding="utf-8")
        assert png_file.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_build_figures_handles_populated_synthetic_input(tmp_path: Path, sample_input: dict) -> None:
    data = sample_input
    for entry in data["five_way_comparison"]["entries"]:
        if entry["status"] == "PLACEHOLDER":
            entry["status"] = "AVAILABLE"
            entry["metrics"]["correct_rate"] = 0.62
            entry["metrics"]["decision_point_accuracy"] = 0.35
    data["latency_breakdown"]["aol_zero_latency_approx"]["api_aol_zero_latency_correct_rate"] = 0.58
    for row in data["latency_breakdown"]["per_model_latency_ms"]:
        if row["p50_ms"] is None:
            row["p50_ms"] = 1800
            row["p95_ms"] = 3200
    data["e6_verdict"]["status"] = "AVAILABLE"
    data["e6_verdict"]["verbatim_verdict_text"] = "SYNTHETIC_TEST_VERDICT"

    custom_input = tmp_path / "synthetic_unified.json"
    custom_input.write_text(json.dumps(data), encoding="utf-8")
    out_dir = tmp_path / "out"

    proc = subprocess.run(
        [sys.executable, str(BUILD_SCRIPT), "--input", str(custom_input), "--out-dir", str(out_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"build_figures.py failed on populated synthetic input: {proc.stderr}"
    for stem in EXPECTED_FIGURE_STEMS:
        assert (out_dir / f"{stem}.svg").is_file()
    assert not (out_dir / "fig4_e8_information_ladder.svg").exists()   # E8 figures only when the e8 section exists


def test_build_figures_draws_e8_figures_when_section_present(tmp_path: Path, sample_input: dict) -> None:
    data = sample_input
    data["e8"] = {
        "schema": "e8_unified_v1", "conclusion": "INCONCLUSIVE", "identity_status": "UNCONFIRMED",
        "accuracy": {"laya_typed|L0c": 0.4, "laya_typed|L1": 0.5, "qwen7b|L4": 0.6, "B1|L0c": 0.3, "NEAREST_RED|L2": 0.55},
        "first_option_rate": {"qwen7b|L4|p0": 0.6, "qwen7b|L4|p1": 0.4}, "order_agreement": {"qwen7b|L4": 0.7},
        "verdicts": {"H1a": "INCONCLUSIVE"},
        "part2": {"B1": {"follow_rate": 0.75, "wrong_person_only_s": 8.0, "wrong_camera_s": 4.0, "false_lock_s": 0.0, "lost_s": 8.6}},
        "early_switch_s": {"B1+qwen7b@L4": {"median_s": 0.2, "n": 3, "values": [-0.2, 0.2, 1.0]}},
    }
    inp = tmp_path / "with_e8.json"
    inp.write_text(json.dumps(data), encoding="utf-8")
    out_dir = tmp_path / "out"
    proc = subprocess.run([sys.executable, str(BUILD_SCRIPT), "--input", str(inp), "--out-dir", str(out_dir)],
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    for stem in EXPECTED_FIGURE_STEMS + ("fig4_e8_information_ladder", "fig5_e8_position_bias", "fig6_e8_part2_errors",
                                         "fig7_e8_early_switch"):
        assert (out_dir / f"{stem}.svg").is_file()
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    names = {item["filename"] for item in manifest["figures"]}
    assert "fig6_e8_part2_errors.svg" in names
    assert names == {path.name for path in out_dir.glob("*.svg")}


@pytest.mark.parametrize(
    "mutator",
    [
        lambda d: d.pop("schema_version"),
        lambda d: d.__setitem__("schema_version", "wrong_v99"),
        lambda d: d.pop("five_way_comparison"),
        lambda d: d.pop("latency_breakdown"),
    ],
)
def test_build_figures_fails_cleanly_on_invalid_schema(tmp_path: Path, sample_input: dict, mutator) -> None:
    data = sample_input
    mutator(data)
    bad_input = tmp_path / "bad.json"
    bad_input.write_text(json.dumps(data), encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(BUILD_SCRIPT), "--input", str(bad_input), "--out-dir", str(tmp_path / "out")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0, "build_figures.py must fail cleanly on invalid schema"
    assert "ERROR:" in proc.stderr


def test_figures_md_and_readme_preserve_required_wording() -> None:
    figures_md = (FIGURES_DIR / "FIGURES.md").read_text(encoding="utf-8")
    report_readme = (REPORT_DIR / "README.md").read_text(encoding="utf-8")

    for stem in (*EXPECTED_FIGURE_STEMS, FIG8_STEM):
        assert f"{stem}.svg" in figures_md

    for doc_name, text in (("FIGURES.md", figures_md), ("report/README.md", report_readme)):
        assert "UNCONFIRMED" in text, f"{doc_name} must state UNCONFIRMED identity"
        assert "PLACEHOLDER" in text, f"{doc_name} must mark pending slots as PLACEHOLDER"
        assert "Colab" in text and "local demo" in text, (
            f"{doc_name} must distinguish Colab latency from local demo latency"
        )
        assert DATAPACK_MANIFEST_SHA256 in text, f"{doc_name} must cite datapack MANIFEST SHA-256"
        assert "no hand-copied numbers" not in text, f"{doc_name} must use honest provenance wording"
        for hyp in ("H8a", "H8b", "H8c", "H8d"):
            assert hyp in text, f"{doc_name} must preserve E5 verdict {hyp}"


def test_build_figures_generates_fig8_on_e6_formal_input(tmp_path: Path) -> None:
    assert E6_FORMAL_INPUT.is_file(), "Missing formal E6/E7 input JSON"
    proc = subprocess.run(
        [sys.executable, str(BUILD_SCRIPT), "--out-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"build_figures.py failed on e6_formal_input.json: {proc.stderr}\n{proc.stdout}"

    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "unified_analysis_v1"
    assert manifest["identity_status"] == "UNCONFIRMED"
    assert manifest["input_file"] == "report/figures/e6_formal_input.json"
    assert manifest["vega_status"] in ("PENDING", "AVAILABLE")
    stems = (*EXPECTED_FIGURE_STEMS, FIG8_STEM, *POSTER_FIGURE_STEMS)
    names = {item["filename"] for item in manifest["figures"]}
    assert {f"{stem}.svg" for stem in stems} <= names
    assert names == {p.name for p in tmp_path.glob("*.svg")}
    assert not [p for p in tmp_path.iterdir() if p.suffix in {".png", ".jpg"}]

    for stem in (*EXPECTED_FIGURE_STEMS, FIG8_STEM):
        svg_file = tmp_path / f"{stem}.svg"
        assert svg_file.is_file() and svg_file.stat().st_size > 1000
        assert "<svg" in svg_file.read_text(encoding="utf-8")

    assert "\u2212" not in BUILD_SCRIPT.read_text(encoding="utf-8"), "build_figures.py must not use U+2212 minus"


def test_e6_formal_input_has_available_e7_d416_and_e8_r1_numbers() -> None:
    data = json.loads(E6_FORMAL_INPUT.read_text(encoding="utf-8"))
    assert data["identity_status"] == "UNCONFIRMED"
    assert "#780" in data.get("e8_status", "")

    entries = {e["party_id"]: e for e in data["five_way_comparison"]["entries"]}
    for pid, expected in (
        (
            "laya_text",
            {
                "wrong_cam_s": 280.8,
                "right_cam_wrong_person_s": 94.4,
                "wrong_target_s": 375.2,
                "lost_s": 43.6,
                "blind_lock_s": 169.0,
                "correct_rate": 0.493,
                "dp_correct": 8,
                "dp_total": 68,
                "expired_rate": 55 / 601,
                "format_fallback_rate": 0.0,
            },
        ),
        (
            "laya_typed",
            {
                "wrong_cam_s": 254.0,
                "right_cam_wrong_person_s": 69.8,
                "wrong_target_s": 323.8,
                "lost_s": 55.4,
                "blind_lock_s": 180.8,
                "correct_rate": 0.541,
                "dp_correct": 12,
                "dp_total": 68,
                "expired_rate": 50 / 602,
                "format_fallback_rate": 0.0,
            },
        ),
    ):
        assert pid in entries, f"Missing E7 entry {pid}"
        assert entries[pid]["status"] == "AVAILABLE", f"{pid} must be AVAILABLE"
        assert "e7_replay_laya_pertick_json" in entries[pid].get("secondary_provenance_source_ids", [])
        for k, v in expected.items():
            assert entries[pid]["metrics"][k] == pytest.approx(v, abs=1e-3), f"{pid}.{k} mismatch"

    # Verify AO-L dual provenance & zero-latency approximation (#737)
    assert entries["api_aol"]["provenance_source_id"] == "e5_report_md"
    assert "e7_coord_recheck_json" in entries["api_aol"].get("secondary_provenance_source_ids", [])

    aol_zero = entries["api_aol_zero_latency"]
    assert aol_zero["status"] == "AVAILABLE"
    assert aol_zero["is_approximation"] is True
    assert aol_zero["metrics"]["correct_rate"] == pytest.approx(0.5741, abs=1e-4)
    assert aol_zero["metrics"]["delta_correct_rate"] == pytest.approx(0.3260, abs=1e-4)

    approx = data["latency_breakdown"]["aol_zero_latency_approx"]
    assert approx["status"] == "AVAILABLE"
    assert approx["is_approximation"] is True
    assert approx["api_aol_zero_latency_correct_rate"] == pytest.approx(0.5741, abs=1e-4)
    assert approx["delta_correct_rate"] == pytest.approx(0.3260, abs=1e-4)

    # Verify E7 & E8 r1 sections
    e7 = data["e7_error_breakdown"]
    assert e7["status"] == "AVAILABLE"
    assert e7["decision"] == "D416"
    assert e7["source_evidence_sha256"] == "00dd4f31cf3519e6103277a52233984771e010f32787d10ea7a18d766da67000"
    assert e7["replay_evidence_sha256"] == "52ebc98a5c5e4c2a2367da6668c626fea5f3bb1b9876211a98950f77031a050c"
    assert "這個題目設計下" in e7["conclusion_wording"]

    e8 = data["e8_r1"]
    assert e8["mandatory_label"] == "探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後"
    assert e8["part2_closed_loop"]["h2_verdict"] == "NOT_TESTED"  # D424 #5
    assert e8["part2_closed_loop"]["h2_l2_exploratory_verdict"] == "INCONCLUSIVE"
    assert e8["part1_single_point"]["selected_arm"] == "laya_typed@L1"
    assert len(e8["part2_closed_loop"]["groups"]) == 8


def test_report_wording_cost_direction_and_exclusions() -> None:
    """Evidence documents keep the full verdict wording; poster and slides are covered by test_poster_figures.py."""
    figures_md = (FIGURES_DIR / "FIGURES.md").read_text(encoding="utf-8")
    report_readme = (REPORT_DIR / "README.md").read_text(encoding="utf-8")
    reader_readme = (REPORT_DIR / "README_讀者版.md").read_text(encoding="utf-8")
    formal_json = E6_FORMAL_INPUT.read_text(encoding="utf-8")

    assert f"{FIG8_STEM}.svg" in figures_md
    assert "fig4_e6_formal_results" not in figures_md

    # No stale awaiting #732 or awaiting PR #726
    for doc_name, text in (("FIGURES.md", figures_md), ("report/README.md", report_readme)):
        assert "awaiting PR #726" not in text, f"{doc_name} still has stale awaiting PR #726 text"
        assert "awaiting #732" not in text, f"{doc_name} still has stale awaiting #732 text"

    # Required conclusion wording & forbidden wording across all report artifacts
    for name, text in (
        ("FIGURES.md", figures_md),
        ("report/README.md", report_readme),
        ("README_讀者版.md", reader_readme),
        ("e6_formal_input.json", formal_json),
    ):
        assert "這個題目設計下" in text, f"{name} must include D416 conclusion wording '這個題目設計下'"
        assert "改良後仍未證實優於現有規則" in text, f"{name} must include E6 P2 conclusion wording"
        assert "不可能優於規則" not in text, f"{name} must NOT claim '不可能優於規則'"
        assert "laya 不行" not in text, f"{name} must NOT claim 'laya 不行'"
        assert "UNCONFIRMED" in text, f"{name} must preserve UNCONFIRMED identity"
        assert "探索性；獨立複核 #782（#810）已合併 c00559d6；laya B／C 重播依 D423 延後" in text, f"{name} must include E8 r1 label"

        # Cost dual display: ApiGuard estimate + platform reconciliation + E6-only UNKNOWN
        for token in ("32.57", "70.74", "48.22", "UNKNOWN"):
            assert token in text, f"{name} missing dual cost token {token!r}"

        # TRUE_DEPARTURE X2 separated from X12/X13 unexecuted/uncomputed
        assert "樣本中無此分層，不報數字（X2）" in text, f"{name} missing TRUE_DEPARTURE X2 wording"
        assert "未執行（X12" in text, f"{name} missing X12 unexecuted wording"
        assert "未計算（X13" in text, f"{name} missing X13 uncomputed wording"
        assert not re.search(r"single_dp_acc[^。\n]{0,30}=\s*n=0", text), (
            f"{name} must never report single_dp_acc as n=0"
        )

        # P2 direction & D406 deviation X10
        assert "差值＝Agent 組 − B1" in text, f"{name} missing P2 direction wording"
        assert "偏離 X10" in text, f"{name} missing D406 偏離 X10 wording"


def test_costs_preserve_estimates_reconciliation_and_later_spend() -> None:
    with (DATA_DIR / "costs.csv").open(encoding="utf-8", newline="") as fh:
        by_amount = {row["usd"]: row for row in csv.DictReader(fh)}
    source = "docs/evaluation/E6_EXECUTION_RECORD_V1.md"
    for amount in ("38.17", "32.571", "70.741", "48.22", "41.78", "UNKNOWN"):
        row = by_amount[amount]
        assert row["source_path"] == source
        line = (REPO_ROOT / source).read_text(encoding="utf-8").splitlines()[int(row["source_line"]) - 1]
        assert amount in line
    e8b = by_amount["0.449501"]
    assert e8b["source_path"] == "report/data/e8_vega_results.json"
    assert e8b["source_line"] == "/e8b/groups/OAI/cost/usd"
    assert "平台讀數之後" in e8b["basis"]


def test_paper_datapack_is_current_and_includes_vega() -> None:
    """report/data/ matches a fresh build_data.py run, and Vega numbers come from e8_vega_results.json."""
    proc = subprocess.run([sys.executable, str(DATA_DIR / "build_data.py"), "--check"], capture_output=True, text=True,
                          cwd=REPO_ROOT)
    assert proc.returncode == 0, f"report/data is stale: {proc.stderr}\n{proc.stdout}"

    vega = json.loads((DATA_DIR / "e8_vega_results.json").read_text(encoding="utf-8"))
    assert vega["schema"] == "report.e8_vega_results.v1"
    if vega["status"] != "COMPLETE":
        return
    run = vega["final_run"]
    import csv as _csv

    with open(DATA_DIR / "group_results.csv", encoding="utf-8") as fh:
        rows = {r["group"]: r for r in _csv.DictReader(fh) if r["experiment"] == "E8_VEGA"}
    assert float(rows["VEGA"]["follow_rate"]) == vega[run]["groups"]["VEGA"]["follow_rate"]
    assert float(rows["B1"]["wrong_camera_s"]) == vega[run]["groups"]["B1_same_time"]["wrong_camera_s"]
    assert rows["VEGA"]["source_line"] == f"/{run}/groups/VEGA"

    values = json.loads((DATA_DIR / "datapack.json").read_text(encoding="utf-8"))["values"]
    assert values["E8_VEGA.stop.verdict"]["value"] == vega[run]["stop_rule"]["verdict"]
    assert values["E8_VEGA.choice.vega_choice_hits"]["source"].startswith("report/data/e8_vega_results.json:/")


PAPER_DIR = REPORT_DIR / "paper"
PAPER_DOCX = PAPER_DIR / "amidst_q1q5_report.docx"
PAPER_TEX = PAPER_DIR / "latex" / "amidst_q1q5_report.tex"
PAPER_PDF = PAPER_DIR / "latex" / "amidst_q1q5_report.pdf"
HEADING_NUMBER = re.compile(r"^(第[一二三四五六七八九十]+章|\d+(?:\.\d+)+)　")


def _docx_headings(path: Path) -> list[str]:
    import html
    import zipfile

    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    heads = []
    for para in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        if re.search(r'<w:pStyle w:val="Heading[123]"/>', para):
            text = html.unescape("".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", para)))
            heads.append(HEADING_NUMBER.sub("", text))
    return heads


def _tex_headings(text: str) -> list[str]:
    heads = re.findall(r"^\\(?:chapter|section|subsection)\*?\{(.*?)\}(?:\\label\{[^}]*\})?$", text, re.M)
    return [re.sub(r"\\allowbreak\{\}", "", h).replace("\\_", "_").replace("\\&", "&") for h in heads]


def test_paper_latex_matches_docx_headings_without_placeholders() -> None:
    """The LaTeX report (build_latex.py) has the same chapters and sections as the .docx; no xelatex here."""
    assert PAPER_TEX.is_file() and PAPER_PDF.is_file()
    text = PAPER_TEX.read_text(encoding="utf-8")
    docx_heads = _docx_headings(PAPER_DOCX)
    assert len(docx_heads) > 40
    assert _tex_headings(text) == docx_heads
    assert "【待填" not in text
    assert "{P." not in text and "{P." not in PAPER_DOCX.read_bytes().decode("latin-1")
    for macro in ("SchoolName", "DepartmentName", "AdvisorName", "StudentName", "StudentID", "ReportDate",
                  "AckNameOne", "AckNameTwo", "AckNameThree"):
        assert f"\\newcommand{{\\{macro}}}" in text
    figures = re.findall(r"\\includegraphics\[[^]]*\]\{([^}]*)\}", text)
    assert figures and all(f.startswith("../figures/") and (PAPER_TEX.parent / f).is_file() for f in figures)
