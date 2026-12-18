"""Encode each eligible sanitized review once, under the same single-input BGE policy as the human experiment."""

import argparse
import gzip
import hashlib
import json
import time
from pathlib import Path
import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer
from human_data import ANNOTATION, human_rows


@torch.inference_mode()
def main(snapshot, output, device):
    assert (
        hashlib.sha256((snapshot / "model.safetensors").read_bytes()).hexdigest()
        == "c7c1988aae201f80cf91a5dbbd5866409503b89dcaba877ca6dba7dd0a5167d7"
    )
    frame = ANNOTATION / "data/starfield.clean.jsonl.gz"
    assert (
        hashlib.sha256(frame.read_bytes()).hexdigest()
        == "15135ec3691c7f9912aad7f8d9a3c5ac92355b29a830c897e18db88d312a92ac"
    )
    tok = AutoTokenizer.from_pretrained(str(snapshot), local_files_only=True)
    model = (
        AutoModel.from_pretrained(str(snapshot), local_files_only=True, use_safetensors=True)
        .eval()
        .to(device)
    )
    if device == "mps":
        model = model.half()
    start = time.time()
    with gzip.open(frame, "rt") as stream:
        posts = [(r["id"], r["text"]) for r in map(json.loads, stream)]
    assert len(posts) == len(dict(posts)) == 118863
    texts = dict(posts)
    assert all(texts[t["review_id"]] == t["text"] for t in human_rows())
    # Reuse deterministic vectors for identical strings, but preserve every distinct ID.
    words = list(dict.fromkeys(texts.values()))
    lookup = {v: i for i, v in enumerate(words)}
    match = np.array([lookup[x] for x in texts.values()], dtype=np.int32)
    encoded = []
    for j in range(0, len(words), 512):
        encoded.extend(
            tok(
                words[j : j + 512],
                truncation=True,
                max_length=512,
                return_attention_mask=False,
                return_token_type_ids=False,
            )["input_ids"]
        )
    widths = (16, 32, 48, 64, 96, 128, 192, 256, 384, 512)
    lens = np.array(list(map(len, encoded)))
    buckets = np.searchsorted(widths, lens)
    vectors = np.empty((len(words), 768), dtype="float32")
    print(
        device,
        len(words),
        "distinct inputs, seconds for tokenization",
        round(time.time() - start, 2),
        flush=True,
    )
    count = 0
    for i, width in enumerate(widths):
        group = np.flatnonzero(buckets == i)
        batch = min(192, max(8, 4096 // width))
        for j in range(0, len(group), batch):
            ix = group[j : j + batch]
            ids = np.zeros((len(ix), width), dtype=np.int64)
            for row, k in enumerate(ix):
                ids[row, : lens[k]] = encoded[k]
            ids = torch.from_numpy(ids).to(device)
            emb = model(
                input_ids=ids, attention_mask=ids.ne(tok.pad_token_id).long()
            ).last_hidden_state[:, 0]
            vectors[ix] = torch.nn.functional.normalize(emb.float(), dim=1).cpu().numpy()
        count += len(group)
        assert np.isfinite(vectors[group]).all()
        print(
            "Longest input",
            width,
            "encoded",
            count,
            "elapsed",
            round(time.time() - start, 1),
            flush=True,
        )
    assert count == len(words)
    np.savez(
        output,
        ids=np.array(list(texts)),
        index=match,
        vectors=vectors,
        n=lens[match],
        device=device,
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--model-dir", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--device", choices=("cpu", "mps"), default="cpu")
    k = a.parse_args()
    main(k.model_dir, k.out, k.device)
