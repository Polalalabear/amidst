"""Recompute the comparison figures offline from a privately supplied package."""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from statistics import median

PROJECT = Path(__file__).resolve().parents[2]
INDEX = "ea0f90896ceeb7493362661d8f059ec1bee62c9b78f9fd7038ceeee427b7ce67"
LEGACY_INDEX = "ef23a5dfa543ac22e3c14e43cd9b1c8137cda12b5604dd6e9eaecf7c8b50d5a2"
SOURCE = "f7e1c6a7c8be0584e92dd359925dcc78dcd0c3a12d98586de22ee71092599173"
LIMITS = ("0.2", "1", "2", "3", "5", "10", "30")
GROUPS = {5: ("Terra", "Sol", "Astra"), 28: ("全問", "分流")}
BASE = "製作圖表/"
SUMMARY = {5: "時限比較/run/summary.csv", 28: "分流時限/results.csv"}
EVENTS = {5: "時限比較/run/switches.csv", 28: "分流時限/switches.csv"}
WAITS = "分流時限/aligned_waits.csv"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def table(raw, columns, size=None):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    fields = reader.fieldnames or []
    require(len(fields) == len(set(fields)) and set(columns) <= set(fields), "Invalid CSV header")
    rows = list(reader)
    require(
        rows and all(None not in r and None not in r.values() for r in rows), "Invalid CSV width"
    )
    require(size is None or len(rows) == size, "Unexpected CSV length")
    return rows


def check_report(root):
    folder = root / "report/data"
    evidence = json.loads((folder / "cross_model_evidence.json").read_bytes())
    require(evidence["schema"] == "amidst.report.cross-model-evidence.v1", "Unsupported evidence")
    raw = (folder / "cross_model_sources.json").read_bytes()
    require(digest(raw) == evidence["source_index_sha256"] == SOURCE, "Source index SHA mismatch")
    cohort = evidence["cohort_28_segments"]
    require(cohort["segments"] == 28 and cohort["tick_s"] == 0.2, "Unexpected cohort")
    records = evidence["tracking_rows"]
    rows = table((folder / "cross_model_tracking.csv").read_bytes(), records[0].keys(), 41)
    for row, x in zip(rows, records, strict=True):
        require(row == {k: "" if v is None else str(v) for k, v in x.items()}, "CSV/JSON mismatch")
        vis, blind, total = (x[k] for k in ("visible_ticks", "blind_ticks", "all_ticks"))
        require(
            vis == cohort["visible_ticks"]
            and blind == cohort["blind_ticks"]
            and total == vis + blind == cohort["all_ticks"],
            "Tracking denominators differ",
        )
        require(
            x["visible_wrong_ticks"] + x["blind_false_lock_ticks"] == x["all_wrong_lock_ticks"],
            "Wrong-lock counts differ",
        )
        for k, num, den in [
            ("follow_pct", "correct_ticks", vis),
            ("blind_false_lock_pct", "blind_false_lock_ticks", blind),
            ("all_wrong_lock_pct", "all_wrong_lock_ticks", total),
        ]:
            require(
                0 <= x[num] <= den and abs(x[k] - 100 * x[num] / den) < 1e-6,
                "Tracking rates differ",
            )
    return len(rows)


def verify(read, expected=None):
    raw = read("SHA256SUMS")
    allowed = (INDEX, LEGACY_INDEX) if expected is None else (expected,)
    require(digest(raw) in allowed, "Unexpected SHA256SUMS identity")
    files = {}
    for line in raw.decode("utf-8").splitlines():
        checksum, sep, name = line.partition("  ")
        require(
            sep
            and re.fullmatch("[0-9a-f]{64}", checksum)
            and name not in files
            and not any(part in ("", ".", "..") for part in name.split("/"))
            and ":" not in name
            and chr(92) not in name,
            "Unsafe or duplicate manifest entry",
        )
        content = read(name)
        require(digest(content) == checksum, "File SHA mismatch: " + name)
        files[name] = content
    return files


def package(path):
    if path.is_file():
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            require(len(names) == len(set(names)), "Duplicate ZIP entries")

            def read(name):
                require(z.getinfo(name).file_size < 32 * 1024 * 1024, "Oversized input")
                return z.read(name)

            return verify(read)
    root = path.resolve(strict=True)

    def read_local(name):
        p = (root / name).resolve(strict=True)
        require(p.is_relative_to(root) and p.is_file(), "Invalid package path")
        return p.read_bytes()

    return verify(read_local)


def number(value):
    if value in ("", "None"):
        return None
    n = float(value)
    require(math.isfinite(n) and n >= 0, "Invalid measurement")
    return n


def quant(values):
    ordered = sorted(values)
    require(ordered, "Empty event intersection")
    return median(ordered), ordered[math.ceil(0.95 * len(ordered)) - 1]


def observation(r, n, waits):
    five = n == 5

    def value(a, b=None):
        return number(r[a if five or not b else b])

    key = r["key" if five else "arm"]
    model = r["model" if five else "mode"]
    clock = r["mode" if five else "clock"]
    deadline = value("limit_s", "extra_limit_s")
    if model in ("ReID+DT", "local"):
        clock = "local"
        model = "純本機"
        limit = "本機"
    else:
        model = {"all": "全問", "split": "分流"}.get(model, model)
        limit = f"{deadline:g}" if deadline is not None else ("30" if clock == "live" else "全收")
        limits = LIMITS if clock == "live" else (*LIMITS, "60", "全收")
        require(
            clock in ("live", "pause") and model in GROUPS[n] and limit in limits,
            "Unrecognized condition",
        )
    a = dict(
        sample=n,
        clock=clock,
        model=model,
        d=limit,
        rec=value("recall_pct"),
        err=value("wrong_lock_pct"),
        false=value("false_alarm_pct"),
        ok=value("correct"),
        wrong=value("wrong_lock"),
        alarm=value("false_lock"),
        reach=value("hit", "switch_success"),
        right=value("target_correct", "switched_to_correct_target"),
        already=value("already", "at_destination"),
        miss=value("missed"),
        unknown=value("unknown") + value("censored"),
        src=value("source_p50_s", "switch_source_p50_s"),
        src95=value("source_p95_s", "switch_source_p95_s"),
        wall=value("wall_p50_s", "switch_wall_p50_s"),
        wall95=value("wall_p95_s", "switch_wall_p95_s"),
        ask=value("eligible", "requests"),
        use=value("applied", "accepted"),
        late=value("expired"),
        end=value("after_end"),
        absent=value("missing"),
        tout=value("timeout") if five else 0,
        hold=value("added_s", "wait_total_s"),
        play=value("playback_s"),
        qual=value("eligible"),
        recovery=None if five else value("reacquired"),
        cap=value("added_missing_full_s", "wait_missing_at_limit_s"),
    )
    if clock == "local":
        a.update(ask=0, absent=0)
    a["pct"] = 100 * a["use"] / a["ask"] if a["ask"] else None
    if not five:
        aux = waits[key]
        require(number(aux["wait_total_s"]) == a["hold"], "Waiting totals differ")
        if a["cap"] is None:
            require(limit == "全收" and number(aux["missing_cap_s"]) == 60, "Unexpected wait cap")
            a["cap"] = number(aux["wait_missing_at_limit_s"])
    require(
        a["ask"] == sum(a[k] for k in ("use", "late", "end", "absent", "tout")), "Request imbalance"
    )
    require(clock != "live" or a["hold"] == 0, "Live clock unexpectedly stalled")
    return a


def compare_counts(a, den):
    vis, total, blind, events = den
    require(
        total == vis + blind and abs(a["play"] - a["hold"] - total / 5) < 1e-5,
        "Source clock mismatch",
    )
    for rate, num, size in [("rec", "ok", vis), ("err", "wrong", total), ("false", "alarm", blind)]:
        require(
            0 <= a[num] <= size and abs(a[rate] - 100 * a[num] / size) < 1e-5,
            "Invalid tracking rate",
        )
    require(sum(a[k] for k in ("reach", "already", "miss", "unknown")) == events, "Event imbalance")
    a["slower"] = a["play"] / (total / 5)


def pair(n, model, d, idx, den):
    live, lm = idx[n, model, "live", d]
    pause, pm = idx[n, model, "pause", d]
    same = sorted(lm.keys() & pm.keys())
    out = {
        "影片段數": n,
        "組別": model,
        "時限（秒）": d,
        "可見格": den[0],
        "全部格": den[1],
        "不可見格": den[2],
        "換鏡事件": den[3],
        "兩組均成功換鏡": len(same),
    }
    for prefix, a, ev in [("即時", live, lm), ("非即時", pause, pm)]:
        for k, label in [
            ("rec", "召回率（%）"),
            ("err", "鎖定錯誤率（%）"),
            ("false", "誤報率（%）"),
            ("reach", "相符換鏡"),
            ("already", "已到"),
            ("miss", "漏切"),
            ("use", "採納"),
            ("absent", "缺答"),
            ("hold", "總停等（秒）"),
            ("wall95", "全部成功換鏡含停等 p95（秒）"),
        ]:
            out[prefix + label] = a[k]
        for j, clock in enumerate(("來源", "含停等")):
            p50, p95 = quant([ev[event][j] for event in same])
            out[prefix + "共同成功換鏡" + clock + " p50（秒）"] = p50
            out[prefix + "共同成功換鏡" + clock + " p95（秒）"] = p95
            if j:
                a.update(pair95=p95, pairCount=len(same))
    for k, label, size in zip(
        ("ok", "wrong", "alarm"), ("召回率", "鎖定錯誤率", "誤報率"), den[:3], strict=True
    ):
        out["非即時減即時" + label + "（百分點）"] = round(100 * (pause[k] - live[k]) / size, 6)
    return out


def rebuild(files):
    waits = {r["arm"]: r for r in table(files[WAITS], ["arm", "wait_total_s", "missing_cap_s"], 33)}
    require(len(waits) == 33, "Duplicate wait conditions")
    rows = []
    idx = {}
    denominators = {}
    for n in GROUPS:
        five = n == 5
        field = "key" if five else "arm"
        overview = table(
            files[SUMMARY[n]], [field, "mode", "playback_s", "recall_pct"], 49 if five else 33
        )
        if five:
            den = tuple(int(overview[0][k]) for k in ("visible", "total", "blind", "required"))
        else:
            v = json.loads(files["分流時限/verification.json"])
            den = tuple(
                v[k] for k in ("visible_ticks", "total_ticks", "blind_ticks", "requires_switch")
            )
        denominators[n] = den
        events = {r[field]: {} for r in overview}
        require(len(events) == len(overview), "Repeated condition key")
        seen = set()
        for item in table(files[EVENTS[n]], [field, "id" if five else "event"]):
            key = item[field]
            eid = item["id" if five else "event"]
            require((key, eid) not in seen and key in events, "Invalid event ID")
            seen.add((key, eid))
            if five and item["switch"] != "HIT":
                continue
            src = number(item["seconds" if five else "source_s"])
            wall = number(item["wall_seconds" if five else "wall_s"])
            require(
                wall >= src and (not five or item["class_at_switch"] == "CORRECT"), "Bad switch"
            )
            events[key][eid] = (src, wall)
        for r in overview:
            a = observation(r, n, waits)
            compare_counts(a, den)
            hits = events[r[field]]
            require(len(hits) == a["reach"] == a["right"], "Incorrect switch count")
            for j, kind in enumerate(("src", "wall")):
                p50, p95 = quant([event[j] for event in hits.values()])
                require(
                    abs(p50 - a[kind]) < 1e-6 and abs(p95 - a[kind + "95"]) < 1e-6,
                    "Quantile mismatch",
                )
            key = n, a["model"], a["clock"], a["d"]
            require(key not in idx, "Duplicate condition")
            idx[key] = (a, hits)
            rows.append(a)
    pairs = [
        pair(n, m, d, idx, denominators[n])
        for n, models in GROUPS.items()
        for m in models
        for d in LIMITS
    ]
    require(len(rows) == 82 and len(pairs) == 35, "Incomplete comparison")
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=pairs[0])
    writer.writeheader()
    writer.writerows(pairs)
    layout = files[BASE + "layout.html"].decode()
    require(layout.count("/*DATA*/") == 1, "Unexpected HTML template")
    content = layout.replace(
        "/*DATA*/", json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    )
    generated = {
        BASE + "data.json": json.dumps(rows, ensure_ascii=False).encode(),
        BASE + "同時限配對.csv": out.getvalue().encode("utf-8-sig"),
        "追蹤比較圖.html": content.encode(),
    }
    for name, raw in generated.items():
        require(raw == files[name], "Regenerated bytes differ: " + name)
    return generated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="Private directory or ZIP")
    parser.add_argument("--output", type=Path, help="New directory outside the project")
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--charts-only", action="store_true", help="Skip the project report check")
    args = parser.parse_args()
    if not args.bundle and (args.output or args.charts_only):
        parser.error("--output and --charts-only require --bundle")
    if not args.charts_only:
        print("Validated report rows:", check_report(args.project))
    if args.bundle:
        files = package(args.bundle)
        generated = rebuild(files)
        if not args.output:
            print("Verified", len(files), "files. Matched 82 conditions and 35 pairs in memory.")
            return
        output = args.output.resolve()
        for base in (args.project.resolve(), PROJECT, args.bundle.resolve()):
            require(
                not output.is_relative_to(base), "Use a private output directory outside the inputs"
            )
        output.mkdir(parents=True, exist_ok=False)
        for name, raw in generated.items():
            target = output / name
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as f:
                f.write(raw)
        print("Verified", len(files), "files. Matched 82 conditions and 35 pairs byte for byte.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile, csv.Error) as exc:
        sys.exit(f"Offline check failed: {exc}")
