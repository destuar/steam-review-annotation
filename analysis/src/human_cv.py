"""Human-only rerun. Fixed settings, no prompt scores or weak labels as features."""

import argparse
import re
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import average_precision_score, confusion_matrix
from training import normalize
from training import R1_PARAMS
from human_data import human_rows, allocate, OUT

MODELS = ["length", "surface", "lemma", "prefix", "chunks", "sentences", "average"]


def evaluate(y, mask, scores, fold):
    counts = []
    for k in (10, 30, 50):
        picks = []
        for group in np.unique(fold):
            part = np.flatnonzero(fold == group)
            picks.extend(part[np.argsort(-scores[part], kind="stable")[:k]])
        counts.append(int(y[picks].sum()))
    tn, fp, fn, tp = map(int, confusion_matrix(y, mask, labels=[0, 1]).ravel())
    return dict(
        n=len(y),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        read=tp + fp,
        p=tp / max(tp + fp, 1),
        r=tp / (tp + fn),
        f1=2 * tp / (2 * tp + fp + fn),
        ap=average_precision_score(y, scores),
        hits10=counts[0],
        hits30=counts[1],
        hits50=counts[2],
    )


def main(embeddings, repeats):
    rows = human_rows()
    df = pd.DataFrame(rows)
    y = df.useful.to_numpy()
    encoded = np.load(embeddings)
    assert np.array_equal(encoded["ids"], df.review_id)
    assert encoded["revision"].item() == "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
    df["tokens"] = encoded["tokens"]
    df["sentences"] = encoded["sentence_count"]
    lengths = np.log1p([[len(re.findall(r"\w+", t)), len(t)] for t in df.text])
    features = {k: encoded[k] for k in ("prefix", "chunks", "sentences")}
    strings = {"surface": df.text, "lemma": df.text.map(normalize)}
    summary, per_fold, predictions = [], [], []
    OUT.mkdir(exist_ok=True, parents=True)
    for seed in range(332, 332 + repeats):
        fold = np.array(allocate(rows, seed))
        if seed == 332:
            manifest = df.drop(columns="text").assign(fold=fold)
            manifest.to_csv(OUT / "human_folds.csv", index=False)
        scores = {m: np.full(len(y), np.nan) for m in MODELS}
        for group in "ABC":
            tr, te = np.flatnonzero(fold != group), np.flatnonzero(fold == group)
            assert len(tr) == 200 and len(te) == 100 and y[te].sum() in (30, 31)
            assert not set(df.review_id.iloc[tr]) & set(df.review_id.iloc[te])
            for m in MODELS:
                if m == "average":
                    scores[m][te] = (scores["surface"][te] + scores["prefix"][te]) / 2
                else:
                    if m in strings:
                        # Allow rare terms in just 200 training reviews. No vocabulary sharing.
                        vec = TfidfVectorizer(**{**R1_PARAMS, "min_df": 1})
                        a = vec.fit_transform(strings[m].iloc[tr])
                        b = vec.transform(strings[m].iloc[te])
                    elif m == "length":
                        s = StandardScaler().fit(lengths[tr])
                        a, b = s.transform(lengths[tr]), s.transform(lengths[te])
                    else:
                        a, b = features[m][tr], features[m][te]
                    model = LogisticRegression(
                        C=10,
                        class_weight="balanced",
                        max_iter=3000,
                        solver="liblinear",
                        random_state=seed,
                    )
                    model.fit(a, y[tr])
                    assert model.n_iter_[0] < model.max_iter
                    scores[m][te] = model.predict_proba(b)[:, 1]
                z = scores[m][te]
                per_fold.append(
                    dict(seed=seed, model=m, fold=group, **evaluate(y[te], z >= 0.5, z, fold[te]))
                )
        for m, s in scores.items():
            assert np.isfinite(s).all()
            summary.append(dict(seed=seed, model=m, **evaluate(y, s >= 0.5, s, fold)))
        predictions.append(
            pd.DataFrame(dict(seed=seed, review_id=df.review_id, fold=fold, useful=y, **scores))
        )
    pd.concat(predictions).to_csv(OUT / "human_oof.csv", index=False, float_format="%.10f")
    pd.DataFrame(per_fold).to_csv(OUT / "human_per_fold.csv", index=False, float_format="%.6f")
    pooled = pd.DataFrame(summary)
    pooled.to_csv(OUT / "human_cv.csv", index=False, float_format="%.6f")
    stats = pooled.groupby("model", sort=False).agg(
        f1_mean=("f1", "mean"),
        f1_sd=("f1", "std"),
        f1_min=("f1", "min"),
        f1_max=("f1", "max"),
        mean_hits30=("hits30", "mean"),
        mean_hits50=("hits50", "mean"),
    )
    stats.to_csv(OUT / "human_stability.csv", float_format="%.6f")
    print(pooled[pooled.seed == 332].round(4).to_string(index=False))
    print(stats.round(4))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--embeddings", required=True)
    parser.add_argument("--repeats", default=20, type=int)
    a = parser.parse_args()
    main(a.embeddings, a.repeats)
