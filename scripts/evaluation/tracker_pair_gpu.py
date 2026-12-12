"""Frozen, label-free GPU benchmark. Read one numeric JPEG pair per request."""

import argparse
import hashlib
import io
import json
import math
import os
import time
import zipfile
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

MODELS = {
    "siglip2": "google/siglip2-base-patch16-224",
    "embed": "Qwen/Qwen3-VL-Embedding-2B",
    "rank": "Qwen/Qwen3-VL-Reranker-2B",
    "vl35": "Qwen/Qwen3.5-2B",
    "space": "Qwen/Qwen3.5-2B",
    "space4": "Qwen/Qwen3.5-4B",
}
PAIR_SHA = "a483ceb4bf4129c29f42c49453178825ba3eefe0dbc4a6c405822a4d5016c3b1"
ORDER = (
    "Determine whether the two images show the same person across camera views. "
    "Clothing color alone is insufficient."
)
SYSTEM = (
    "Judge whether the Document meets the requirements based on the Query and the Instruct "
    'provided. Note that the answer can only be "yes" or "no".'
)


CONTEXT_SHA = "769cecab2028b7ba9f27b040a8f71672993b617028f75a083ad38d81e381313d"


def context_text(row):
    seconds, displacement, hops = row
    routes = "unknown" if hops is None else str(hops)
    return (
        f" Estimated context: {seconds:.1f} seconds elapsed, "
        f"projected displacement {displacement:.1f} m, "
        f"camera graph hops {routes}. Zero hops means the same camera. "
        "Allow 1.5 m position error and up to 2.5 m/s. Nearby people can be different."
    )


def prompt(key, processor):
    def line(text):
        return dict(type="text", text=text)

    image = dict(type="image")
    if key == "embed":
        system = "Represent the user's input."
        user = [image]
    elif key == "rank":
        system = SYSTEM
        user = [line("<Instruct>: " + ORDER), line("<Query>:"), image, line("\n<Document>:"), image]
    else:
        system = 'Answer with just "yes" or "no".'
        user = [image, image, line(ORDER)]
    messages = [dict(role="system", content=[line(system)]), dict(role="user", content=user)]
    return processor.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
    )


def build(key, revision):
    import torch
    import transformers as hf

    repo = MODELS[key]
    kwargs = dict(revision=revision, trust_remote_code=False, token=False)
    processor = hf.AutoProcessor.from_pretrained(repo, **kwargs)
    cls = hf.AutoModel if key in ("siglip2", "embed") else hf.AutoModelForImageTextToText
    model = cls.from_pretrained(repo, dtype=torch.float16, **kwargs).to("cuda").eval()
    if key != "siglip2":
        text = prompt(key, processor)
        if key != "embed":
            ids = [processor.tokenizer.encode(t, add_special_tokens=False) for t in ("no", "yes")]
            if any(len(i) != 1 for i in ids):
                raise ValueError("expected single-token answers")
            tokens = [i[0] for i in ids]

    def infer(images, context=None):
        if key == "siglip2":
            inputs = processor.image_processor(images=images, return_tensors="pt").to(
                "cuda", torch.float16
            )
            output = model.get_image_features(**inputs)
            features = getattr(output, "pooler_output", output)
        else:
            inputs = processor(
                text=[
                    text if context is None else text.replace(ORDER, ORDER + context_text(context))
                ]
                * (2 if key == "embed" else 1),
                images=images,
                return_tensors="pt",
                do_resize=False,
                padding=True,
            ).to("cuda", torch.float16)
            if key == "embed":
                features = model(**inputs, use_cache=False).last_hidden_state[:, -1]
            else:
                logits = (
                    model(**inputs, use_cache=False, logits_to_keep=1).logits[0, -1, tokens].float()
                )
                return (logits[1] - logits[0]).item()
        return torch.nn.functional.cosine_similarity(
            features[0].float(), features[1].float(), dim=0
        ).item()

    return infer


def run(key, revision, archive, output, limit):
    import torch
    import transformers
    from PIL import Image

    if hashlib.sha256(archive.read_bytes()).hexdigest() != PAIR_SHA:
        raise ValueError("pair bank mismatch")
    if len(revision) != 40 or not 1 <= limit <= 1792:
        raise ValueError("expected a pinned revision and 1..1792 pairs")
    torch.set_num_threads(2)
    torch.manual_seed(0)
    torch.cuda.reset_peak_memory_stats()
    geometry = None
    if key in ("space", "space4"):
        raw = (archive.parent / "geometry.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != CONTEXT_SHA:
            raise ValueError("invalid projection inputs")
        geometry = json.loads(raw)
    infer = build(key, revision)
    run_info = dict(
        key=key,
        repo=MODELS[key],
        revision=revision,
        archive=PAIR_SHA,
        context=CONTEXT_SHA if geometry else None,
        code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        gpu=torch.cuda.get_device_name(),
        torch=torch.__version__,
        transformers=transformers.__version__,
        dtype="fp16",
        batch=1,
        warmup=5,
        n=limit,
    )
    print(run_info, flush=True)
    with torch.inference_mode(), zipfile.ZipFile(archive) as pairs, output.open("x") as f:
        for i in range(-5, limit):
            data = pairs.read(f"{max(0, i):04}.jpg")
            torch.cuda.synchronize()
            start = time.perf_counter_ns()
            with Image.open(io.BytesIO(data)) as image:
                size = (160, 320)
                images = [
                    image.crop((x, 0, x + 160, 320)).convert("RGB").resize(size) for x in (0, 180)
                ]
            score = infer(images, geometry[max(0, i)] if geometry else None)
            if not math.isfinite(score):
                raise ValueError(f"nonfinite score at {i}")
            torch.cuda.synchronize()
            elapsed = (time.perf_counter_ns() - start) * 1e-9
            if i >= 0:
                f.write(json.dumps(dict(i=i, value=score, seconds=elapsed)) + "\n")
            if i % 200 == 0:
                f.flush()
                print(key, i, score, elapsed, flush=True)
    run_info["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    run_info["sha256"] = hashlib.sha256(output.read_bytes()).hexdigest()
    with output.with_suffix(".json").open("x") as f:
        json.dump(run_info, f, indent=2)
    print("complete", key, run_info["sha256"], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("key", choices=MODELS)
    ap.add_argument("revision")
    ap.add_argument("archive", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--limit", type=int, default=1792)
    run(**vars(ap.parse_args()))
