"""Offline FP16 scoring of a shuffled, label-free text-to-image bank on one GPU."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import re
import time
from pathlib import Path
from zipfile import ZipFile

BANK_SHA = "bc563b9b8cd9f951c69b68754f12fb15a7b469e22649f827c898515b7f502db5"
VOLUMES = {
    "views1.zip": "84c5db2178f570bea7804c635cc1b8ae1682a0980991381809ebc4362ce77ed3",
    "views2.zip": "2cd07c5aaf1ff009267c59ad2640670dd8351f723ef4c3eb26505124bfcb4fd0",
}
MODELS = {
    "embed": ("Qwen/Qwen3-VL-Embedding-2B", "9f2f7e710d6d81056aa5c0a4f04764fec6bb7bda"),
    "rank": ("Qwen/Qwen3-VL-Reranker-2B", "4bd860ac4f15ad1897a214615cccc700f8f71818"),
}
ORDER = "Retrieve images that satisfy all clothing and presence conditions in the query."
SYSTEM = (
    "Judge whether the Document meets the requirements based on the Query and the Instruct "
    'provided. Note that the answer can only be "yes" or "no".'
)
WARMUP = 5


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_bank(root):
    path = root / "text-input.json"
    if sha(path) != BANK_SHA:
        raise ValueError("Text/image bank mismatch")
    data = json.loads(path.read_bytes())
    images, queries = data["images"], data["queries"]
    if (len(queries), len(images), len(set(images))) != (5, 56, 56) or any(
        not re.fullmatch(r"[0-9]{6}\.png", f) for f in images
    ):
        raise ValueError("Unexpected candidate set")
    pixels = {}
    for file, expected in VOLUMES.items():
        archive = root / file
        if sha(archive) != expected:
            raise ValueError(f"Wrong archive: {file}")
        with ZipFile(archive) as z:
            for name in set(images).intersection(z.namelist()):
                if name in pixels:
                    raise ValueError("Repeated image path")
                pixels[name] = z.read(name)
    if len(pixels) != len(images):
        raise ValueError("Incomplete candidate set")
    return [
        (q, i, text, pixels[name])
        for q, text in enumerate(queries)
        for i, name in enumerate(images)
    ]


def prompt(processor, text=None, rank=False):
    def line(value):
        return {"type": "text", "text": value}

    image = {"type": "image"}
    if rank:
        system = SYSTEM
        content = [
            line("<Instruct>: " + ORDER),
            line("<Query>: " + text),
            line("\n<Document>:"),
            image,
        ]
    else:
        system = "Represent the user's input."
        content = [line(text)] if text is not None else [image]
    return processor.apply_chat_template(
        [{"role": "system", "content": [line(system)]}, {"role": "user", "content": content}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )


def scorer(key):
    import torch
    import transformers as hf

    repo, revision = MODELS[key]
    kw = dict(revision=revision, trust_remote_code=False, token=False, local_files_only=True)
    processor = hf.AutoProcessor.from_pretrained(repo, **kw)
    cls = hf.AutoModel if key == "embed" else hf.AutoModelForImageTextToText
    model = cls.from_pretrained(repo, dtype=torch.float16, **kw).to("cuda").eval()
    if key == "rank":
        ids = [
            processor.tokenizer.encode(token, add_special_tokens=False) for token in ("no", "yes")
        ]
        if any(len(i) != 1 for i in ids):
            raise ValueError("Expected single-token answers")
        tokens = [i[0] for i in ids]

    def infer(text, image):
        if key == "embed":
            q = processor(text=[prompt(processor, text)], return_tensors="pt", padding=True)
            query = model(**q.to("cuda", torch.float16), use_cache=False).last_hidden_state[0, -1]
        template = prompt(processor, text, rank=True) if key == "rank" else prompt(processor)
        inputs = processor(
            text=[template], images=[image], return_tensors="pt", do_resize=False, padding=True
        ).to("cuda", torch.float16)
        if key == "embed":
            doc = model(**inputs, use_cache=False).last_hidden_state[0, -1]
            return torch.nn.functional.cosine_similarity(query.float(), doc.float(), dim=0).item()
        logits = model(**inputs, use_cache=False, logits_to_keep=1).logits[0, -1, tokens].float()
        return (logits[1] - logits[0]).item()

    return infer


def run(key, root):
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
        HF_HUB_DISABLE_TELEMETRY="1",
    )
    os.environ.setdefault("HF_HOME", str(root / "hfcache"))
    import torch
    import transformers
    from PIL import Image

    work = load_bank(root)
    output = root / f"text-{key}.jsonl"
    receipt = output.with_suffix(".json")
    if output.exists() or receipt.exists():
        raise FileExistsError("Select a fresh output before another run")
    torch.set_num_threads(2)
    torch.manual_seed(0)
    torch.cuda.reset_peak_memory_stats()
    infer = scorer(key)
    repo, revision = MODELS[key]
    info = dict(
        key=key,
        repo=repo,
        revision=revision,
        bank=BANK_SHA,
        code=sha(Path(__file__)),
        gpu=torch.cuda.get_device_name(),
        torch=torch.__version__,
        transformers=transformers.__version__,
        dtype="fp16",
        batch=1,
        n=len(work),
        warmup=WARMUP,
    )
    print(info, flush=True)
    with torch.inference_mode(), output.open("x", encoding="utf-8") as stream:
        for order in range(-WARMUP, len(work)):
            q, i, text, raw = work[max(order, 0)]
            torch.cuda.synchronize()
            start = time.perf_counter_ns()
            with Image.open(io.BytesIO(raw)) as rgb:
                if rgb.size != (320, 180):
                    raise ValueError("Unexpected frame size")
                image = Image.new("RGB", (320, 192))
                image.paste(rgb.convert("RGB"), (0, 6))
            value = infer(text, image)
            torch.cuda.synchronize()
            seconds = (time.perf_counter_ns() - start) / 1e9
            if not math.isfinite(value):
                raise ValueError("Non-finite model score")
            if order >= 0:
                stream.write(json.dumps(dict(q=q, i=i, value=value, seconds=seconds)) + "\n")
                if order % 40 == 0:
                    print(key, order, seconds, flush=True)
                    stream.flush()
    info.update(peak_allocated_bytes=torch.cuda.max_memory_allocated(), sha256=sha(output))
    with receipt.open("x", encoding="utf-8") as stream:
        json.dump(info, stream, indent=2)
    print("complete", key, info["sha256"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", choices=MODELS)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    options = parser.parse_args()
    run(options.key, options.root)
