"""Standalone CUDA detector benchmark. Reads only numeric PNGs and verified model assets."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import time
from pathlib import Path
from zipfile import ZipFile

WEIGHTS = {
    "rtdetr.pth": "3ba8b5c909c9a1c4f21e96d0a7251ab1a485093955ca327d0061fef8d33c66f0",
    "yolo26n.pt": "9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef",
    "yolo26s.pt": "646f8bc3fe0a656803d95c294f7852321748cb29d13466a1af8862e2db384a1b",
}
TREE_SHA = "4ec929f33a3bba48e738290dd4de82240afd81a4a76685ae06027ab69646417a"
YOLO_VERSION = "8.4.0"
BATCH = 8
WARMUP = 10
MIN_SCORE = 0.05


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_sha(files):
    return sha("".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode())


def validate_assets(files):
    sources = {k: v for k, v in files.items() if k not in WEIGHTS}
    if any(not k.startswith("src/") or not k.endswith(".py") or ".." in k for k in sources):
        raise ValueError("Unexpected source path")
    if source_sha(sources) != TREE_SHA:
        raise ValueError("Unexpected RT-DETR source")
    for name, digest in WEIGHTS.items():
        if sha(files[name]) != digest:
            raise ValueError(f"Unexpected weight {name}")


def unpack_assets(folder):
    parts = sorted(folder.glob("models.[0-9][0-9][0-9]"))
    with ZipFile(io.BytesIO(b"".join(p.read_bytes() for p in parts))) as z:
        files = {name: z.read(name) for name in z.namelist()}
    validate_assets(files)
    dest = folder / "runtime"
    for name, raw in files.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as f:
                f.write(raw)
        if path.is_symlink() or path.read_bytes() != raw:
            raise ValueError("Unexpected runtime content")
    return dest


def rt_detr(model_dir):
    """Load the official RT-DETR R18 checkpoint following the project's production adapter."""
    import importlib
    import types

    import torch

    if "src" in sys.modules:
        raise RuntimeError("Run the benchmark as a standalone process")
    for module in ("src", "src.core", "src.nn", "src.nn.backbone", "src.zoo", "src.zoo.rtdetr"):
        namespace = types.ModuleType(module)
        namespace.__path__ = [str(model_dir / module.replace(".", "/"))]
        sys.modules[module] = namespace
    sys.modules["src.core"].register = importlib.import_module("src.core.yaml_utils").register
    backbone = importlib.import_module("src.nn.backbone.presnet").PResNet
    encoder = importlib.import_module("src.zoo.rtdetr.hybrid_encoder").HybridEncoder
    decoder = importlib.import_module("src.zoo.rtdetr.rtdetr_decoder").RTDETRTransformer
    model_cls = importlib.import_module("src.zoo.rtdetr.rtdetr").RTDETR
    post_cls = importlib.import_module("src.zoo.rtdetr.rtdetr_postprocessor").RTDETRPostProcessor
    model = model_cls(
        backbone(depth=18, return_idx=[1, 2, 3], freeze_at=-1, freeze_norm=False, pretrained=False),
        encoder(in_channels=[128, 256, 512], expansion=0.5, eval_spatial_size=[640, 640]),
        decoder(
            num_classes=80,
            feat_channels=[256] * 3,
            num_decoder_layers=3,
            eval_spatial_size=[640, 640],
        ),
    )
    ckpt = torch.load(model_dir / "rtdetr.pth", map_location="cpu", weights_only=True)
    model.load_state_dict(ckpt["ema"]["module"] if "ema" in ckpt else ckpt["model"], strict=True)
    model = model.deploy().eval().float().cuda()
    post = post_cls(num_classes=80, remap_mscoco_category=False).deploy().eval().cuda()
    sizes = torch.tensor([[640, 640]] * BATCH, device="cuda")

    def predict(x):
        labels, boxes, scores = post(model(x), sizes)
        return torch.cat((boxes, scores.unsqueeze(-1), labels.float().unsqueeze(-1)), -1)

    return predict


def yolo(model_dir, name):
    from ultralytics import YOLO

    model = YOLO(str(model_dir / f"{name}.pt"), task="detect", verbose=False).model
    if model.names[0] != "person":
        raise ValueError("Incompatible category map")
    model = model.float().eval().fuse(verbose=False).cuda()

    def predict(x):
        output = model(x)
        return output[0] if isinstance(output, tuple) else output

    return predict


def letterbox(im):
    from PIL import Image

    if im.size != (320, 180) or im.mode != "RGB":
        raise ValueError("Expected a 320 x 180 RGB frame")
    square = Image.new("RGB", (640, 640), (114, 114, 114))
    square.paste(im.resize((640, 360), Image.Resampling.BILINEAR), (0, 140))
    return square


def people(prediction):
    """Undo 2x resizing and 140 px vertical padding. Keep COCO person only."""
    out = []
    for x0, y0, x1, y1, p, _ in prediction[
        (prediction[:, 5] == 0) & (prediction[:, 4] >= MIN_SCORE)
    ].tolist():
        x0, y0 = max(0, x0 / 2), max(0, (y0 - 140) / 2)
        x1, y1 = min(320, x1 / 2), min(180, (y1 - 140) / 2)
        if x1 > x0 and y1 > y0:
            out.append([x0, y0, x1, y1, p])
    return out


def timed(predict, images):
    import numpy as np
    import torch

    torch.cuda.synchronize()
    t0 = time.perf_counter_ns()
    array = np.stack([np.asarray(letterbox(im)) for im in images])
    tensor = torch.from_numpy(array).permute(0, 3, 1, 2).contiguous().float().div_(255).cuda()
    torch.cuda.synchronize()
    t1 = time.perf_counter_ns()
    output = predict(tensor)
    torch.cuda.synchronize()
    t2 = time.perf_counter_ns()
    if output.ndim != 3 or output.shape[0] != BATCH or output.shape[2] != 6:
        raise ValueError(f"Expected batched postprocessed predictions, got {output.shape}")
    boxes = [people(pred) for pred in output.cpu().numpy()]
    t3 = time.perf_counter_ns()
    return {"ms": (t3 - t0) / 1e6, "gpu_ms": (t2 - t1) / 1e6, "boxes": boxes}


def read_views(folder):
    from PIL import Image

    images = []
    archives = {}
    for path in sorted(folder.glob("views*.zip")):
        archives[path.name] = sha(path.read_bytes())
        with ZipFile(path) as z:
            for item in z.infolist():
                if item.filename != f"{len(images):06d}.png" or item.file_size > 200_000:
                    raise ValueError("Unexpected view archive")
                with Image.open(io.BytesIO(z.read(item))) as im:
                    if im.size != (320, 180) or im.mode != "RGB" or im.info:
                        raise ValueError("Unexpected frame format or metadata")
                    images.append(im.copy())
    if len(images) != 2368:
        raise ValueError(f"Expected 2368 frames, got {len(images)}")
    return images, archives


def run(folder, output):
    os.environ.update(
        YOLO_OFFLINE="true",
        YOLO_AUTOINSTALL="false",
        YOLO_VERBOSE="false",
        YOLO_CONFIG_DIR=str(folder / "settings"),
    )
    import numpy
    import PIL
    import torch
    import torchvision
    import ultralytics

    if ultralytics.__version__ != YOLO_VERSION:
        raise RuntimeError(f"Expected ultralytics=={YOLO_VERSION}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required")
    if output.exists():
        raise FileExistsError(output)
    torch.set_num_threads(2)
    torch.manual_seed(7)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    model_dir = unpack_assets(folder)
    images, archives = read_views(folder)
    models = {
        "rtdetr": rt_detr(model_dir),
        "yolo26n": yolo(model_dir, "yolo26n"),
        "yolo26s": yolo(model_dir, "yolo26s"),
    }
    meta = {
        "gpu": torch.cuda.get_device_name(0),
        "cuda": torch.version.cuda,
        "torch": str(torch.__version__),
        "torchvision": str(torchvision.__version__),
        "ultralytics": ultralytics.__version__,
        "numpy": numpy.__version__,
        "pillow": PIL.__version__,
        "python": sys.version.split()[0],
        "precision": "FP32",
        "batch": BATCH,
        "warmup": WARMUP,
        "min_score": MIN_SCORE,
        "archives": archives,
        "models": WEIGHTS,
        "rt_source": TREE_SHA,
        "runner": sha(Path(__file__).read_bytes()),
    }
    print(json.dumps(meta), flush=True)
    names = list(models)
    with torch.inference_mode(), output.open("x") as f:
        for i in range(WARMUP):
            for fn in models.values():
                timed(fn, images[i * BATCH : (i + 1) * BATCH])
        f.write(json.dumps(meta) + "\n")
        for i in range(0, len(images), BATCH):
            j = (i // BATCH) % len(names)
            batch = images[i : i + BATCH]
            results = {k: timed(models[k], batch) for k in names[j:] + names[:j]}
            f.write(json.dumps({"first": i, "results": results}, allow_nan=False) + "\n")
            if i % (40 * BATCH) == 0:
                print(f"{i + BATCH}/{len(images)}", flush=True)
                f.flush()
    print(f"Done: {output.name} {sha(output.read_bytes())}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--folder", type=Path, default=Path("."))
    ap.add_argument("--output", type=Path, default=Path("detections.jsonl"))
    args = ap.parse_args()
    run(args.folder.resolve(), args.output)
