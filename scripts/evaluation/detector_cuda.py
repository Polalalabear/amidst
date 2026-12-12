"""Compare three YOLO26s paths on identical synthetic RGB batches, without labels."""

import json
import os
import time
from pathlib import Path

if __package__:
    from . import detector_runner as base
else:
    import detector_runner as base

ARMS = ("host", "device", "mixed")


def enlarge(x, axis):
    """2x bilinear with clamped edges and half-up rounding after each axis."""
    import torch

    n = x.shape[axis]
    pairs = (x.narrow(axis, 0, n - 1), x.narrow(axis, 1, n - 1))
    prev = torch.cat((x.narrow(axis, 0, 1), pairs[0]), dim=axis)
    nxt = torch.cat((pairs[1], x.narrow(axis, n - 1, 1)), dim=axis)
    center = 3 * x + 2
    return (
        torch.stack((prev + center, center + nxt), dim=axis + 1)
        .flatten(axis, axis + 1)
        .mul_(0.25)
        .floor_()
    )


def pixels(batch, device):
    import numpy as np
    import torch

    if device:
        raw = np.stack([np.asarray(im) for im in batch])
        x = torch.from_numpy(raw).cuda().permute(0, 3, 1, 2).contiguous().float()
        x = enlarge(enlarge(x, 3), 2)
        return torch.nn.functional.pad(x, (0, 0, 140, 140), value=114)
    raw = np.stack([np.asarray(base.letterbox(im)) for im in batch])
    return torch.from_numpy(raw).permute(0, 3, 1, 2).contiguous().float()


def clock():
    import torch

    torch.cuda.synchronize()
    return time.perf_counter_ns()


def timed(predict, batch, mode):
    import torch

    t0 = clock()
    x = pixels(batch, mode != "host").div_(255).cuda()
    t1 = clock()
    with torch.autocast("cuda", enabled=mode == "mixed", dtype=torch.float16):
        pred = predict(x)
    t2 = clock()
    if pred.ndim != 3 or pred.shape[0] != base.BATCH or pred.shape[2] != 6:
        raise ValueError("Unexpected detector output")
    boxes = [base.people(row) for row in pred.float().cpu().numpy()]
    t3 = time.perf_counter_ns()
    return dict(
        ms=(t3 - t0) / 1e6,
        prep_ms=(t1 - t0) / 1e6,
        gpu_ms=(t2 - t1) / 1e6,
        post_ms=(t3 - t2) / 1e6,
        boxes=boxes,
    )


def order(i):
    j = i % len(ARMS)
    return ARMS[j:] + ARMS[:j]


VARIANTS = ("240x135", "160x90", "80x45", "jpeg25", "motion7", "dark")


def degrade(im, variant):
    """Change one input property, preserving field of view and reference coordinates."""
    from io import BytesIO

    import numpy as np
    from PIL import Image, ImageEnhance

    if variant not in VARIANTS:
        raise ValueError("Unknown image condition")
    if variant == "dark":
        return ImageEnhance.Brightness(im).enhance(0.4)
    if variant == "jpeg25":
        stream = BytesIO()
        im.save(stream, format="JPEG", quality=25, subsampling=2)
        stream.seek(0)
        with Image.open(stream) as image:
            return image.convert("RGB")
    if variant == "motion7":
        x = np.pad(np.asarray(im, dtype=np.uint16), ((0, 0), (3, 3), (0, 0)), mode="edge")
        avg = (sum(x[:, i : i + im.width] for i in range(7)) + 3) // 7
        return Image.fromarray(avg.astype("uint8"))
    w, h = map(int, variant.split("x"))
    return im.resize((w, h), Image.Resampling.BILINEAR).resize(im.size, Image.Resampling.BILINEAR)


def run(folder):
    os.environ.update(
        YOLO_OFFLINE="true",
        YOLO_AUTOINSTALL="false",
        YOLO_VERBOSE="false",
        YOLO_CONFIG_DIR=str(folder / "settings"),
    )
    import PIL
    import torch
    import ultralytics

    if ultralytics.__version__ != base.YOLO_VERSION or not torch.cuda.is_available():
        raise ValueError("Expected CUDA and pinned detector")
    weights = base.sha((folder / "yolo26s.pt").read_bytes())
    if weights != base.WEIGHTS["yolo26s.pt"]:
        raise ValueError("Unexpected weights")
    torch.set_num_threads(2)
    torch.manual_seed(7)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    images, archives = base.read_views(folder)
    predict = base.yolo(folder, "yolo26s")
    meta = dict(
        gpu=torch.cuda.get_device_name(0),
        cuda=torch.version.cuda,
        torch=str(torch.__version__),
        ultralytics=ultralytics.__version__,
        pil=PIL.__version__,
        weights=weights,
        archives=archives,
        runner=base.sha(Path(__file__).read_bytes()),
        base=base.sha(Path(base.__file__).read_bytes()),
        batch=base.BATCH,
        warmup=base.WARMUP,
    )
    print(meta, flush=True)
    with torch.inference_mode(), (folder / "cuda.jsonl").open("x") as f:
        f.write(json.dumps(meta) + "\n")
        for i in range(base.WARMUP):
            for arm in order(i):
                timed(predict, images[i * base.BATCH : (i + 1) * base.BATCH], arm)
        for i in range(0, len(images), base.BATCH):
            batch = images[i : i + base.BATCH]
            results = {arm: timed(predict, batch, arm) for arm in order(i // base.BATCH)}
            if not torch.equal(pixels(batch, False), pixels(batch, True).cpu()):
                raise ValueError(f"Pixel mismatch at {i}")
            f.write(json.dumps(dict(first=i, results=results), allow_nan=False) + "\n")
            if i % 320 == 0:
                print(i, flush=True)
        for variant in VARIANTS:
            print("variant", variant, flush=True)
            for i in range(0, len(images), base.BATCH):
                batch = [degrade(im, variant) for im in images[i : i + base.BATCH]]
                boxes = timed(predict, batch, "host")["boxes"]
                f.write(
                    json.dumps(dict(first=i, variant=variant, boxes=boxes), allow_nan=False) + "\n"
                )
    print("done", base.sha((folder / "cuda.jsonl").read_bytes()), flush=True)


if __name__ == "__main__":
    run(Path.cwd())
