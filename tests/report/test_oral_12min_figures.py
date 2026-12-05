"""Exercise the oral-defense figure generator through its command-line entry point."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "report" / "build_oral_12min_figures.py"
STEMS = ("fig_robustness_lofo_compact", "fig_vlm_4way_calibration")


def _generate(out_dir: Path) -> None:
    subprocess.run(
        [sys.executable, str(SCRIPT), "--out-dir", str(out_dir)], cwd=REPO_ROOT, check=True
    )


@pytest.fixture(scope="module")
def figure_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out_dir = tmp_path_factory.mktemp("oral_12min")
    _generate(out_dir)
    return out_dir


@pytest.mark.parametrize("stem", STEMS)
def test_svg_is_clean_and_parseable(figure_dir: Path, stem: str) -> None:
    path = figure_dir / f"{stem}.svg"
    raw = path.read_bytes()
    assert raw.startswith(b"<?xml ")
    assert raw.endswith(b"\n")
    assert all(line == line.rstrip() for line in raw.decode("utf-8").splitlines())
    root = ElementTree.fromstring(raw)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"
    assert root.find(".//{http://www.w3.org/2000/svg}path") is not None


@pytest.mark.parametrize("stem", STEMS)
def test_png_is_valid(figure_dir: Path, stem: str) -> None:
    path = figure_dir / f"{stem}.png"
    with path.open("rb") as stream:
        assert stream.read(8) == b"\x89PNG\r\n\x1a\n"
    with Image.open(path) as img:
        assert img.format == "PNG"
        assert img.size == (2560, 1440)
        img.verify()


def test_exports_are_byte_deterministic(figure_dir: Path, tmp_path: Path) -> None:
    _generate(tmp_path)
    for stem in STEMS:
        for ext in ("svg", "png"):
            filename = f"{stem}.{ext}"
            assert (figure_dir / filename).read_bytes() == (tmp_path / filename).read_bytes()
