"""Period-based replication. Cache input features independently of model labels, then fit and score."""

import argparse
import gzip
import hashlib
import json
import math
import time
from pathlib import Path
import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler
from stratified_models import (
    data,
    load_frame,
    text_key,
    model_fit,
    append,
    lemmatize,
    R1_PARAMS,
    DEST,
    PRODUCTION,
)
from stratified_evaluate import measure
from human_data import ANNOTATION

ROLES = ["train", "validation", "test", "later", "current"]
DATE1 = "2025-01-01"
DATE2 = "2026-06-12"
MODELS = ["surface", "lemma", "glove", "prefix"]


def get_posts():
    a = load_frame()
    base = data()
    keys = set(base.text.map(text_key))
    with gzip.open(ANNOTATION / "data/starfield.clean.jsonl.gz", "rt") as f:
        dt = {
            r["id"]: (r["posted"], r["updated"], r["playtime_minutes"]) for r in map(json.loads, f)
        }
    meta = pd.DataFrame.from_dict(dt, orient="index", columns=["posted", "updated", "minutes"]).loc[
        a.index
    ]
    a = a.join(meta)
    a["key"] = a.text.map(text_key)
    a["position"] = np.arange(len(a))
    a = a[~a.key.isin(keys)].copy()
    assert len(a) == 117603 and not set(base.index) & set(a.index)
    assert not set(base.text.map(text_key)) & set(a.key)
    return a


def assign(a, seed):
    # Assign identical reviews as a unit. The hash is label-independent.
    h = a.key.map(
        lambda t: int.from_bytes(
            hashlib.sha256(f"temporal|{seed}|{t}".encode()).digest()[:8], "big"
        )
        / 2**64
    )
    role = np.select(
        [a.posted >= DATE2, a.posted >= DATE1, h < 0.70, h < 0.85],
        ["current", "later", "train", "validation"],
        default="test",
    )
    z = pd.Series(role, index=a.index)
    past = z.isin(["train", "validation", "test"])
    assert z[past].groupby(a.key[past]).nunique().max() == 1
    return z


def cache(folder):
    a = get_posts()
    ids = a[["posted", "updated", "words", "chars", "position", "recommended"]].copy()
    ids["prior_match"] = a.key.isin(set(a.loc[a.posted < DATE1, "key"])).astype(int)
    ids["updated_later"] = (a.updated >= DATE1).astype(int)
    ids["group"] = pd.factorize(a.key, sort=True)[0]
    forms = {"surface": a.text, "lemma": a.text.map(lemmatize)}
    info = []
    for seed in range(3):
        role = assign(a, seed)
        ids["s" + str(seed)] = role
        for name, strings in forms.items():
            start = time.time()
            vec = TfidfVectorizer(**R1_PARAMS).fit(strings[role == "train"])
            matrix = vec.transform(strings)
            file = folder / f"period-{seed}-{name}.npz"
            sp.save_npz(file, matrix, compressed=False)
            info.append(dict(seed=seed, features=matrix.shape[1], model=name))
            print(
                seed,
                name,
                matrix.shape,
                role.value_counts().to_dict(),
                round(time.time() - start, 1),
                flush=True,
            )
            del vec, matrix
    pd.DataFrame(info).to_csv(DEST / "vocabulary.csv", index=False)
    ids.to_csv(folder / "period_meta.csv")
    ids.drop(columns=["position", "posted", "updated", "recommended"]).to_csv(
        DEST / "period_roles.csv.gz", compression={"method": "gzip", "mtime": 0}
    )


def score_group(y, v, threshold, ids, w):
    pred = v >= threshold
    order = np.lexsort((ids, -v))
    k = math.ceil(len(y) * 0.2)
    top = order[:k]
    rate = y.mean()
    return dict(
        n=len(y),
        useful=int(y.sum()),
        **measure(y, pred.astype(int)),
        ap=average_precision_score(y, v),
        top20=k,
        hits20=int(y[top].sum()),
        p20=y[top].mean(),
        recall20=y[top].sum() / y.sum(),
        lift20=y[top].mean() / rate,
        word_share20=w[top].sum() / w.sum(),
    )


def fit(folder, seed):
    a = pd.read_csv(folder / "period_meta.csv", index_col="review_id")
    source = PRODUCTION / "labels.csv"
    info = json.loads((PRODUCTION / "summary.json").read_text())
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest() == info["labels_sha256"]
        and info["valid"] == 118563
    )
    labels = pd.read_csv(source).set_index("review_id")
    assert a.index.is_unique and len(a) == 117603 and labels.index.is_unique
    a = a.join(labels, validate="one_to_one")
    assert not a.label.isna().any() and a.label.isin([0, 1]).all()
    role = a[f"s{seed}"]
    tr = role.eq("train").to_numpy()
    y = a.label.to_numpy().astype(int)
    L = np.log1p(a[["words", "chars"]].to_numpy())
    L = StandardScaler().fit(L[tr]).transform(L)
    out = a.loc[~tr, ["label", "confidence", "words", "prior_match", "updated_later"]].assign(
        period=role[~tr]
    )
    cache_folder = folder / f"restorable-{seed}"
    cache_folder.mkdir(exist_ok=True)

    def fitted(key, kind, x, v):
        file = cache_folder / (key + ".npy")
        if file.exists():
            out[key] = np.load(file)
        else:
            start = time.time()
            val = model_fit(kind, 10 if kind == "lr" else 1, x, y[tr], v)
            np.save(file, val)
            out[key] = val
            print(seed, key, len(val), "elapsed", round(time.time() - start, 1), flush=True)
        assert np.isfinite(out[key]).all()

    fitted("length", "lr", L[tr], L[~tr])
    for name in MODELS:
        if name in ["surface", "lemma"]:
            X = sp.load_npz(folder / f"period-{seed}-{name}.npz")
        else:
            meta = np.load(folder / ("glove.npz" if name == "glove" else "corpus.npz"))
            pos = a.position.to_numpy()
            assert (meta["ids"][pos] == a.index).all()
            X = meta["vecs"][pos] if name == "glove" else meta["vectors"][meta["index"][pos]]
        assert len(a) == X.shape[0]
        for width in (0, 1):
            suffix = "" if not width else "_plus"
            u = append(X[tr], L[tr], width)
            v = append(X[~tr], L[~tr], width)
            for kind in ("lr", "svm"):
                fitted(name + ("_svm" if kind == "svm" else "") + suffix, kind, u, v)
            del u, v
        del X
    for suff in ["", "_plus"]:
        out["average" + suff] = (out["surface" + suff] + out["prefix" + suff]) / 2
    names = list(out.columns[6:])
    assert len(names) == 19 and names[0] == "length"
    results = []
    groups = {period: out.period.eq(period) for period in ROLES[1:]}
    for g in ["later", "current"]:
        groups[g + "_new"] = groups[g] & out.prior_match.eq(0)
    groups["test_unedited"] = groups["test"] & out.updated_later.eq(0)
    for period, mask in groups.items():
        z = out[mask].sort_index()
        for model in names:
            results.append(
                dict(
                    seed=seed,
                    model=model,
                    period=period,
                    **score_group(
                        z.label.to_numpy(),
                        z[model].to_numpy(),
                        0 if "_svm" in model else 0.5,
                        z.index.to_numpy(),
                        z.words.to_numpy(),
                    ),
                )
            )
    r = pd.DataFrame(results)
    r.to_csv(DEST / f"period_metrics_{seed}.csv", index=False, float_format="%.9f")
    out.to_csv(
        DEST / f"period_scores_{seed}.csv.gz",
        float_format="%.10f",
        compression={"method": "gzip", "mtime": 0},
    )
    print(
        r.query("period=='validation'")
        .nlargest(3, "f1")[["model", "f1", "ap"]]
        .to_string(index=False),
        flush=True,
    )


def summarize():
    scores = pd.concat(
        [pd.read_csv(DEST / f"period_metrics_{s}.csv") for s in range(3)], ignore_index=True
    )
    names = scores.model.unique().tolist()
    avg = scores.groupby(["model", "period"], as_index=False).agg(
        n=("n", "mean"),
        p=("precision", "mean"),
        r=("recall", "mean"),
        f1=("f1", "mean"),
        f1_sd=("f1", "std"),
        ap=("ap", "mean"),
        top_precision=("p20", "mean"),
        top_recall=("recall20", "mean"),
        lift=("lift20", "mean"),
        word_fraction=("word_share20", "mean"),
    )
    avg.to_csv(DEST / "period_summary.csv", index=False, float_format="%.8f")
    selection = []
    for seed in range(3):
        r = scores[(scores.period == "validation") & (scores.seed == seed)]
        best = r.sort_values(["f1", "ap"], ascending=False, kind="stable").iloc[0]
        for _, row in scores[(scores.model == best.model) & (scores.seed == seed)].iterrows():
            selection.append(row.to_dict())
    picked = pd.DataFrame(selection)
    picked.to_csv(DEST / "period_selected.csv", index=False, float_format="%.8f")
    print(
        picked[picked.period.isin(ROLES)][["seed", "model", "period", "n", "f1", "ap", "lift20"]]
        .round(4)
        .to_string(index=False)
    )
    print(
        avg[avg.period == "test"].sort_values("f1", ascending=False).round(3).to_string(index=False)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["cache", "fit", "summary"])
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=[0, 1, 2])
    args = parser.parse_args()
    if args.action == "cache":
        cache(args.features)
    elif args.action == "fit":
        assert args.seed is not None
        fit(args.features, args.seed)
    else:
        summarize()
