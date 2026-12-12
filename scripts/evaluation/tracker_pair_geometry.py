"""Export approximate elapsed time, relative displacement and path length only."""

import argparse
import json
import math
from pathlib import Path

from tracker_pair_replay import BANK, items, v


def projected(frame, box):
    matches = [
        c
        for c in frame["cands"]
        if c["camera_id"] == box["camera_id"]
        and max(abs(a - b) for a, b in zip(box["box"], c["box"], strict=True)) < 0.11
    ]
    if len(matches) != 1 or matches[0]["ground_xy"] is None:
        raise ValueError("missing or ambiguous ground projection")
    return matches[0]["ground_xy"]


def geometry(pair, frames, hops):
    a, b = pair["a"], pair["b"]
    if a["tick"] > b["tick"]:
        raise ValueError("future reference")
    dist = math.dist(projected(frames[a["tick"]], a), projected(frames[b["tick"]], b))
    return [
        (b["tick"] - a["tick"]) / 5,
        round(dist, 1),
        0 if a["camera_id"] == b["camera_id"] else hops.get(a["camera_id"], {}).get(b["camera_id"]),
    ]


def export(output):
    doc = json.loads(v.read_pinned(v.PAIRS, v.PAIRS_SHA))
    if doc["gt_read"] is not False:
        raise ValueError("inference inputs only")
    pairs = {p["pair_id"]: p for p in doc["pairs"]}
    frames = v.N.load(v.N.Pack(v.PACK))["ticks"]
    hops = v.camera_hops(json.loads(v.read_pinned(v.DT_GRAPH, v.DT_GRAPH_SHA)))
    table = []
    for row in items(BANK):
        p = pairs[row["pair_id"]]
        table.append(geometry(p, frames[p["case_id"]], hops))
    with output.open("x") as stream:
        json.dump(table, stream, separators=(",", ":"), allow_nan=False)
    print(v.sha(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    export(**vars(parser.parse_args()))
