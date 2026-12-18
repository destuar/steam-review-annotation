"""Compare maximum-confidence supervision with all labels and five label-count-matched controls.

The encoder is fixed so choosing training IDs cannot change the vocabulary.
No new provider calls. Outcomes are human decisions on the same 100 IDs throughout.
"""

import argparse
from pathlib import Path
import json
import hashlib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from stratified_models import model_fit, DEST, PRODUCTION
from stratified_evaluate import measure, paired, N


def run(folder):
    frame = pd.read_csv(DEST / "period_roles.csv.gz", index_col="review_id")
    path = PRODUCTION / "labels.csv"
    receipt = json.loads((PRODUCTION / "summary.json").read_text())
    assert receipt["labels_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    a = pd.read_csv(path, index_col="review_id")
    tr = a[a.index.isin(frame.index)].copy()
    ref = pd.read_csv(DEST / "reference.csv", index_col="review_id").sort_index()
    test = ref[ref.fold == "C"].copy()
    assert len(tr) == 117603 and tr.index.is_unique and not set(tr.index) & set(ref.index)
    assert len(test) == 100 and test.useful.sum() == 30
    emb = np.load(folder / "corpus.npz", allow_pickle=False)
    ids = pd.Index(emb["ids"])
    ix = ids.get_indexer(tr.index)
    tx = ids.get_indexer(test.index)
    assert min(ix) >= 0 and min(tx) >= 0
    lookup = emb["index"]
    vectors = emb["vectors"]
    x, z = vectors[lookup[ix]], vectors[lookup[tx]]
    y = tr.label.to_numpy()
    yt = test.useful.to_numpy()
    full = pd.read_csv(DEST / "weak_scores.csv", index_col="review_id").loc[test.index]
    assert (full.useful == test.useful).all()
    out = test[["useful"]].copy()
    out["all"] = full.prefix
    masks = {"all": np.ones(len(y), dtype=bool), "max_only": tr.confidence.eq(20).to_numpy()}
    assert 0 < masks["max_only"].sum() < len(y)
    for seed in range(332, 337):
        rng = np.random.default_rng(seed)
        sub = np.zeros(len(y), dtype=bool)
        for label in [0, 1]:
            n = int((masks["max_only"] & (y == label)).sum())
            sub[rng.choice(np.flatnonzero(y == label), size=n, replace=False)] = True
        masks[f"matched_{seed}"] = sub
    rng = np.random.default_rng(332)
    draw = np.hstack([rng.choice(np.flatnonzero(yt == n), size=(N, sum(yt == n))) for n in [0, 1]])
    records = []
    inclusion = pd.DataFrame(index=tr.index)
    for name, mask in masks.items():
        inclusion[name] = mask.astype(int)
        if name != "all":
            out[name] = model_fit("lr", 10, x[mask], y[mask], z)
        score = out[name].to_numpy()
        top = np.argsort(-score, kind="stable")[:20]
        p = (score >= 0.50).astype(int)
        stats = dict(
            condition=name,
            n=int(mask.sum()),
            pos=int(y[mask].sum()),
            **measure(yt, p),
            ap=average_precision_score(yt, score),
            hits20=int(yt[top].sum()),
            **paired(yt, (out["all"].to_numpy() >= 0.50).astype(int), p, draw),
        )
        records.append(stats)
        print(name, stats["n"], stats["pos"], stats["f1"], flush=True)
    dest = DEST / "deployment"
    dest.mkdir(exist_ok=True)
    include = dest / "confidence_membership.csv.gz"
    inclusion.to_csv(include, compression={"method": "gzip", "mtime": 0})
    out.to_csv(dest / "confidence_scores.csv", float_format="%.10f")
    pd.DataFrame(records).to_csv(dest / "confidence_training.csv", index=False, float_format="%.9f")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--features", type=Path, required=True)
    run(a.parse_args().features)
