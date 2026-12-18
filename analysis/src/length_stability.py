"""Sensitivity to reassignment of the human-coded set. Never used to choose a production prompt."""

import argparse
import hashlib
import itertools
import re
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import f1_score, average_precision_score
from stratified_models import (
    data,
    DEST,
    model_fit,
    append,
    allocate,
    OUT,
    human_rows,
    R1_PARAMS,
    lemmatize,
)


def joint_allocate(obs, seed):
    """Match the same quotas within label and collection group, then balance by length.

    Give successive triplets of adjacent lengths one member in each fold. Place
    the unavoidable remainders at the median so tail examples stay in triplets.
    """
    original = allocate(obs, seed)
    result = {}
    strata = sorted(set((r["original"], r["useful"]) for r in obs))
    for source, label in strata:
        ix = [i for i, r in enumerate(obs) if (r["original"], r["useful"]) == (source, label)]
        quota = Counter(original[i] for i in ix)
        k = len(ix) // 3
        extra = [f for f in "ABC" if quota[f] > k]
        assert len(extra) == len(ix) % 3

        def key(i):
            return hashlib.sha256(f'{seed}|{obs[i]["review_id"]}'.encode()).digest()

        ix.sort(key=lambda i: (len(re.findall(r"\w+", obs[i]["text"])), key(i)))
        mid = (len(ix) - len(extra)) // 2
        for i, f in zip(sorted(ix[mid : mid + len(extra)], key=key), extra):
            result[i] = f
        del ix[mid : mid + len(extra)]
        for j in range(0, len(ix), 3):
            for i, f in zip(sorted(ix[j : j + 3], key=key), "ABC"):
                result[i] = f
    assert len(result) == 300
    return [result[i] for i in range(len(obs))]


def main(path, joint):
    a = data()
    obs = human_rows()
    features = np.load(path / "human.npz")
    glove = np.load(path / "glove.npz")
    static = glove["vecs"][pd.Index(glove["ids"]).get_indexer(a.index)]
    vectors = {"glove": static, **{m: features[m] for m in ("prefix", "chunks", "sentences")}}
    assert np.array_equal(features["ids"], a.index)
    stems = a.text.map(lemmatize)
    rows = []
    for seed in range(332, 352):
        split = np.array((joint_allocate if joint else allocate)(obs, seed))
        for group in "ABC":
            tr = split != group
            fitted = StandardScaler().fit(np.log1p(a.loc[tr, ["words", "chars"]]))
            L = fitted.transform(np.log1p(a[["words", "chars"]]))
            y = a.useful.to_numpy()
            pred = {}
            for name in ("surface", "lemma", *vectors):
                if name in ("surface", "lemma"):
                    texts = stems if name == "lemma" else a.text
                    tf = TfidfVectorizer(**{**R1_PARAMS, "min_df": 1}).fit(texts[tr])
                    x = tf.transform(texts)
                else:
                    x = vectors[name]
                for suffix, weight in [("", 0), ("_plus", 1)]:
                    z = append(x, L, weight)
                    pred[name + suffix] = model_fit("lr", 10, z[tr], y[tr], z[~tr])
            for s in ("", "_plus"):
                pred["average" + s] = (pred["prefix" + s] + pred["surface" + s]) / 2
            rows.append(
                pd.DataFrame(
                    dict(seed=seed, review_id=a.index[~tr], fold=group, useful=y[~tr], **pred)
                )
            )
        print("Finished partition", seed, flush=True)
    scores = pd.concat(rows, ignore_index=True).sort_values(["seed", "review_id"])
    assert len(scores) == 6000
    prefix = "balanced_" if joint else ""
    scores.to_csv(DEST / (prefix + "stability_predictions.csv"), index=False, float_format="%.10f")
    summary = []
    for seed, df in scores.groupby("seed"):
        for m in ["surface", "lemma", "glove", "prefix", "chunks", "sentences", "average"]:
            result = dict(seed=seed, model=m)
            for suffix in ("", "_plus"):
                s = m + suffix
                result["f1" + suffix] = f1_score(df.useful, df[s] >= 0.5)
                result["ap" + suffix] = average_precision_score(df.useful, df[s])
                result["hits" + suffix] = (
                    df.sort_values([s, "review_id"], ascending=[False, True])
                    .groupby("fold")
                    .head(30)
                    .useful.sum()
                )
            for metric in ("f1", "ap", "hits"):
                result[metric + "_delta"] = result[metric + "_plus"] - result[metric]
            summary.append(result)
    panel = pd.DataFrame(summary)
    panel.to_csv(DEST / (prefix + "stability.csv"), index=False, float_format="%.8f")
    means = panel.groupby("model").agg(
        f1=("f1", "mean"),
        f1_plus=("f1_plus", "mean"),
        gain=("f1_delta", "mean"),
        improved=("f1_delta", lambda x: int((x > 0).sum())),
        ap=("ap", "mean"),
        ap_plus=("ap_plus", "mean"),
        hits=("hits", "mean"),
        hits_plus=("hits_plus", "mean"),
    )
    print(means.round(4))
    means.to_csv(DEST / (prefix + "stability_summary.csv"), float_format="%.6f")
    if joint:
        summary = []
        for design in ["", "balanced_"]:
            panel = pd.read_csv(DEST / (design + "stability_predictions.csv"))
            panel["words"] = panel.review_id.map(a.words)
            for (seed, fold), x in panel.groupby(["seed", "fold"]):
                assert len(x) == 100 and x.useful.sum() == (30 if fold == "C" else 31)
                summary.append(
                    dict(
                        design="length" if design else "label",
                        seed=seed,
                        fold=fold,
                        n=len(x),
                        useful=x.useful.sum(),
                        words=x.words.sum(),
                        median=x.words.median(),
                        useful_median=x.loc[x.useful == 1, "words"].median(),
                        other_median=x.loc[x.useful == 0, "words"].median(),
                        mean_log=np.log1p(x.words).mean(),
                    )
                )
        pd.DataFrame(summary).to_csv(
            DEST / "stratification_check.csv", index=False, float_format="%.6f"
        )
        return
    held = scores.query("seed==332 and fold=='C'").set_index("review_id")
    main = pd.read_csv(DEST / "human_scores.csv").set_index("review_id")
    assert held.index.equals(main.index)
    for col in held.drop(columns=["seed", "fold", "useful"]):
        assert np.allclose(held[col], main[col], atol=1e-5), col


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--features", type=Path, required=True)
    p.add_argument("--balance-length", action="store_true")
    args = p.parse_args()
    main(args.features, args.balance_length)
