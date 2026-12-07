"""Package only reviewed projection assets and empty presenter templates."""
import argparse
import io
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "oral"
OUT = ROOT / "Amidst-oral-v18.2.zip"


def assignment(name, symbol):
    text = (WEB / "presenter_console" / name).read_text(encoding="utf-8").strip()
    prefix = f"window.{symbol} = "
    if not text.startswith(prefix):
        raise ValueError(name)
    return json.loads(text[len(prefix):].removesuffix(";"))


def package():
    def ids(name):
        html = (WEB / name).read_text(encoding="utf-8")
        return re.findall(r'<section\b[^>]*\bid="([^"]+)"', html)

    pages = ids("index.html")
    if len(set(pages)) != 54 or len(pages) != 54 or pages != ids("print.html"):
        raise ValueError("Check projection and print page IDs")
    notes = assignment("amidst_v15_notes.js", "AMIDST_PRIVATE_NOTES")
    questions = assignment("qa-links.js", "AMIDST_QA_LINKS")
    if notes != dict.fromkeys(pages, "") or questions != {}:
        raise ValueError("Private notes or questions must never be published")
    glossary = assignment("amidst_v15_codes.js", "AMIDST_CODE_GLOSS")
    config = assignment("amidst_v15_presenter_config.js", "AMIDST_PRESENTER_CONFIG")
    if set(glossary) != set(pages) or config["bundleId"] != "v18.2-public":
        raise ValueError("Check glossary IDs and public storage namespace")
    names = (ROOT / "oral-files.txt").read_text(encoding="utf-8").splitlines()
    actual = {p.relative_to(WEB).as_posix() for p in WEB.rglob("*")
              if p.is_file() and p.name != ".DS_Store"}
    if actual != set(names) or len(names) != len(actual):
        raise ValueError(f"Review missing or unexpected files: {actual ^ set(names)}")
    buf = io.BytesIO()
    with ZipFile(buf, "w") as archive:
        for name in names:
            path = WEB / name
            if path.is_symlink() or not path.resolve().is_relative_to(WEB):
                raise ValueError(name)
            info = ZipInfo("Amidst-oral-v18.2/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)
    return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = package()
    if args.check:
        # Compare uncompressed entries, allowing different zlib implementations.
        with ZipFile(io.BytesIO(data)) as expected, ZipFile(OUT) as actual:
            if actual.namelist() != expected.namelist() or any(
                actual.read(n) != expected.read(n) for n in expected.namelist()
            ):
                raise SystemExit("ZIP differs from public sources")
    else:
        OUT.write_bytes(data)
    print("OK", OUT.name)


if __name__ == "__main__":
    main()
