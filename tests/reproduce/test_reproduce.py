"""Synthetic, offline tests. No external research inputs or model calls."""

import hashlib
import importlib.util
import unittest
from unittest.mock import patch
from pathlib import Path

MODULE = Path(__file__).resolve().parents[2] / "scripts/reproduce/reproduce.py"
spec = importlib.util.spec_from_file_location("offline_charts", MODULE)
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def sample_files(path):
    raw = b"fictional"
    index = f"{hashlib.sha256(raw).hexdigest()}  {path}\n".encode()
    return {"SHA256SUMS": index, path: raw}, r.digest(index)


class ManifestTests(unittest.TestCase):
    def test_spaces_unicode(self):
        files, pin = sample_files("範例 測試/a")
        self.assertEqual(r.verify(files.__getitem__, pin), {"範例 測試/a": b"fictional"})

    def test_release_pins(self):
        files, pin = sample_files("item")
        with self.assertRaises(ValueError):
            r.verify(files.__getitem__)
        for constant in ("INDEX", "LEGACY_INDEX"):
            with patch.object(r, constant, pin):
                self.assertEqual(r.verify(files.__getitem__), {"item": b"fictional"})
                with self.assertRaises(ValueError):
                    r.verify(files.__getitem__, "0" * 64)

    def test_tamper(self):
        files, pin = sample_files("a")
        files["a"] = b"changed"
        with self.assertRaises(ValueError):
            r.verify(files.__getitem__, pin)
        files["SHA256SUMS"] = files["SHA256SUMS"] + b"\n"
        with self.assertRaises(ValueError):
            r.verify(files.__getitem__, pin)

    def test_outside_paths(self):
        for path in ("../x", "/root", "C:/x", "a\\b", "x/./y", "x//b"):
            with self.subTest(path=path):
                files, pin = sample_files(path)
                with self.assertRaises(ValueError):
                    r.verify(files.__getitem__, pin)

    def test_duplicate(self):
        files, _ = sample_files("a")
        files["SHA256SUMS"] *= 2
        with self.assertRaises(ValueError):
            r.verify(files.__getitem__, r.digest(files["SHA256SUMS"]))


class SchemaTests(unittest.TestCase):
    def test_csv(self):
        data = "a,b\r\n測試,1\r\n".encode("utf-8-sig")
        self.assertEqual(r.table(data, ["a", "b"], 1), [dict(a="測試", b="1")])
        for blob in [b"a,b,c\n1,3", b"a,a\n1,2", b"a,b\n1,2,3", b"a\n1", b"a,b\n"]:
            with self.assertRaises(ValueError):
                r.table(blob, ["a", "b"])

    def test_finite(self):
        for value in ["-1", "NaN", "Infinity", "x"]:
            with self.assertRaises(ValueError):
                r.number(value)

    def test_percentiles(self):
        self.assertEqual(r.quant(range(1, 21)), (10.5, 19))
        with self.assertRaises(ValueError):
            r.quant([])

    def test_consistent_counts(self):
        row = dict(
            ok=1,
            rec=50,
            wrong=1,
            err=25,
            alarm=1,
            false=50,
            reach=1,
            already=1,
            miss=0,
            unknown=0,
            play=2.8,
            hold=2,
        )
        r.compare_counts(row, (2, 4, 2, 2))
        for key in ["rec", "err", "false", "miss", "play"]:
            with self.assertRaises(ValueError):
                r.compare_counts({**row, key: 77}, (2, 4, 2, 2))

    def test_intersection(self):
        values = dict(
            rec=50,
            err=25,
            false=50,
            reach=2,
            already=0,
            miss=1,
            use=1,
            absent=0,
            hold=0,
            wall95=3,
            ok=1,
            wrong=1,
            alarm=1,
        )
        a, b = values.copy(), values.copy()
        index = {
            (2, "A", "live", "1"): (a, {"x": (2, 2), "z": (0.2, 0.2)}),
            (2, "A", "pause", "1"): (b, {"y": (0, 3), "z": (0.4, 1.3)}),
        }
        result = r.pair(2, "A", "1", index, (2, 4, 2, 3))
        self.assertEqual(result["兩組均成功換鏡"], 1)
        self.assertEqual(a["pair95"], 0.2)
        self.assertEqual(b["pair95"], 1.3)
        self.assertEqual(result["非即時共同成功換鏡來源 p50（秒）"], 0.4)


if __name__ == "__main__":
    unittest.main()
