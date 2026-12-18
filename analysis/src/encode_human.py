"""Encode the 300 references with three pooling policies and one frozen encoder."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import spacy
import torch
from transformers import AutoModel, AutoTokenizer
from human_data import human_rows

REVISION = "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
MODEL = "BAAI/bge-base-en-v1.5"


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


@torch.inference_mode()
def encode(model_dir, out):
    if model_dir:
        sha = hashlib.sha256((model_dir / "model.safetensors").read_bytes()).hexdigest()
        assert sha == "c7c1988aae201f80cf91a5dbbd5866409503b89dcaba877ca6dba7dd0a5167d7"
    kwargs = {"local_files_only": True} if model_dir else {"revision": REVISION}
    tok = AutoTokenizer.from_pretrained(str(model_dir or MODEL), **kwargs)
    encoder = AutoModel.from_pretrained(
        str(model_dir or MODEL), use_safetensors=True, **kwargs
    ).eval()
    nlp = spacy.blank("en")
    nlp.add_pipe("sentencizer")
    rows = human_rows()
    # Deduplicate identical token sequences to share encoder work across policies.
    records, lookup, seqs = [], {}, []
    width = 512 - tok.num_special_tokens_to_add(pair=False)

    def pieces(text):
        ids = tok.encode(text, add_special_tokens=False, truncation=False, verbose=False)
        keys = []
        for offset in range(0, max(1, len(ids)), width):
            part = tuple(ids[offset : offset + width])
            if part not in lookup:
                lookup[part] = len(seqs)
                seqs.append(tok.build_inputs_with_special_tokens(list(part)))
            keys.append(lookup[part])
        return keys, len(ids) + 2

    for row in rows:
        chunks, n_tokens = pieces(row["text"])
        sentences = [pieces(s.text)[0] for s in nlp(row["text"]).sents if s.text.strip()]
        records.append((chunks, sentences or [chunks], n_tokens))
    print(len(seqs), "unique token sequences", flush=True)
    order = sorted(range(len(seqs)), key=lambda k: len(seqs[k]))
    vectors = np.empty((len(order), 768), dtype="float32")
    for start in range(0, len(order), 12):
        keys = order[start : start + 12]
        data = tok.pad(
            {"input_ids": [seqs[k] for k in keys]},
            padding=True,
            return_attention_mask=True,
            return_tensors="pt",
        )
        vectors[keys] = unit(encoder(**data).last_hidden_state[:, 0].numpy())
    first = np.stack([vectors[ch[0]] for ch, _, _ in records])
    full = unit(np.stack([vectors[ch].mean(0) for ch, _, _ in records]))
    sent = unit(
        np.stack(
            [
                np.mean([unit(vectors[ks].mean(0)) for ks in sentences], axis=0)
                for _, sentences, _ in records
            ]
        )
    )
    lens = np.array([n for _, _, n in records])
    n_sent = np.array([len(s) for _, s, _ in records])
    assert np.allclose(first[lens <= 512], full[lens <= 512], atol=1e-6)
    assert all(np.isfinite(z).all() for z in (first, full, sent))
    np.savez(
        out,
        ids=[r["review_id"] for r in rows],
        prefix=first,
        chunks=full,
        sentences=sent,
        tokens=lens,
        sentence_count=n_sent,
        revision=REVISION,
    )
    print(
        json.dumps(
            {
                "reviews": len(rows),
                "truncated": int(sum(lens > 512)),
                "segments": int(n_sent.sum()),
                "model": MODEL,
                "revision": REVISION,
                "spacy": spacy.__version__,
                "torch": torch.__version__,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    encode(args.model_dir, args.out)
