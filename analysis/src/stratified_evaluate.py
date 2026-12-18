"""Compute paired model comparisons on 100 review IDs. Standard bootstrap conditions on observed class counts."""

from collections import Counter
from math import sqrt
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.metrics import average_precision_score, roc_auc_score
from human_data import OUT, ROOT

D = ROOT / "outputs/08_stratified"
N = 10000


def ratio(x, y):
    return x / y if y else 0


def measure(y, p):
    tp = int(np.sum(y * p))
    fp = int(np.sum((1 - y) * p))
    tn = int(np.sum((1 - y) * (1 - p)))
    fn = int(np.sum(y * (1 - p)))
    return dict(
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        read=tp + fp,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, tp + fn),
        f1=ratio(2 * tp, 2 * tp + fp + fn),
    )


def distributions(y, pr, draw):
    yy = y[draw]
    pp = pr[draw]
    return 2 * (yy * pp).sum(1) / (yy.sum(1) + pp.sum(1))


def within(y, score, bands):
    hi = y.astype(bool)
    valid = bands[hi, None] == bands[None, ~hi]
    gap = score[hi, None] - score[None, ~hi]
    return int(valid.sum()), float(((gap > 0) + 0.5 * (gap == 0))[valid].mean())


def paired(y, old, new, draw):
    arr = distributions(y, new, draw) - distributions(y, old, draw)
    lo, hi = np.quantile(arr, [0.025, 0.975])
    fixed = ((old != y) & (new == y)).sum()
    lost = ((old == y) & (new != y)).sum()
    return dict(
        delta=measure(y, new)["f1"] - measure(y, old)["f1"],
        lo=lo,
        hi=hi,
        fixed=fixed,
        lost=lost,
        sign_p=binomtest(int(fixed), int(fixed + lost)).pvalue if fixed + lost else 1.0,
    )


def run(arms):
    samples = pd.read_csv(D / "reference.csv").set_index("review_id").sort_index()
    test = samples.query("fold=='C'").copy()
    y = test.useful.to_numpy()
    w = test.words.to_numpy()
    rng = np.random.default_rng(332)
    assert len(y) == 100 and y.sum() == 30 and w.sum() == 9218
    draw = np.hstack([rng.choice(np.where(y == n)[0], size=(N, sum(y == n))) for n in [0, 1]])
    search = ROOT / "outputs/11_extension"
    locked = json.loads((search / "selection.json").read_text())["selected"]
    ground = pd.read_csv(search / locked / "test.csv").set_index("id").loc[test.index]
    assert np.array_equal(y, ground.gold)
    baseline = pd.read_csv(OUT / "prompt/v01/test.csv").set_index("id").loc[test.index]
    examples = []
    for k, p in [
        ("codebook", baseline.prediction.to_numpy()),
        ("selected", ground.prediction.to_numpy()),
        ("max", (ground.prediction.eq(1) & ground.confidence.eq(20)).to_numpy().astype(int)),
        ("negative_recommendation", 1 - test.recommended.to_numpy()),
        ("always", np.ones_like(y)),
    ]:
        examples.append(
            dict(
                model=k,
                **measure(y, p),
                words=int(np.sum(p * w)),
                word_share=np.sum(p * w) / w.sum(),
            )
        )
    pd.DataFrame(examples).to_csv(D / "screen.csv", index=False, float_format="%.8f")
    comparisons = []
    modelstats = []
    pairings = []
    scores = {}
    minwords = (test.words == 0).sum()
    for a in arms:
        df = pd.read_csv(D / f"{a}_scores.csv").set_index("review_id").sort_index()
        assert (
            df.index.equals(test.index)
            and df.useful.equals(test.useful)
            and df.words.equals(test.words)
        )
        preds = {}
        for col in df.columns:
            if col in {"useful", "words", "chars", "word_band"}:
                continue
            z = df[col].to_numpy()
            cut = 0 if "_svm" in col else 0.5
            p = (z >= cut).astype(int)
            preds[col] = p
            if "_svm" not in col:
                assert z.min() >= 0 and z.max() <= 1
            order = np.argsort(-z, kind="stable")
            top = order[:30]
            half = order[w[order].cumsum() * 2 <= w.sum()]
            npairs, band_auc = within(y, z, df.word_band.to_numpy())
            modelstats.append(
                dict(
                    training=a,
                    model=col,
                    **measure(y, p),
                    ap=average_precision_score(y, z),
                    auc=roc_auc_score(y, z),
                    within_auc=band_auc,
                    pairs=npairs,
                    read_words=w[p == 1].sum(),
                    top_hits=y[top].sum(),
                    top_words=w[top].sum(),
                    half_hits=y[half].sum(),
                    half_read=len(half),
                    half_words=w[half].sum(),
                )
            )
            scores[a, col] = z
        for name in preds:
            if name.endswith(("_plus", "_light", "_words")):
                base = name.rsplit("_", 1)[0]
                comparisons.append(
                    dict(
                        training=a,
                        base=base,
                        alternative=name,
                        **paired(y, preds[base], preds[name], draw),
                    )
                )
        for first, second in [
            ("length", "prefix"),
            ("length", "surface"),
            ("surface", "lemma"),
            ("prefix", "average"),
            ("prefix", "sentences"),
            ("prefix", "chunks"),
            ("surface", "glove"),
        ]:
            if second in preds:
                pairings.append(
                    dict(
                        training=a,
                        base=first,
                        alternative=second,
                        **paired(y, preds[first], preds[second], draw),
                    )
                )
    m = pd.DataFrame(modelstats)
    m.to_csv(D / "metrics.csv", index=False, float_format="%.8f")
    comp = pd.DataFrame(comparisons)
    comp.to_csv(D / "length_deltas.csv", index=False, float_format="%.8f")
    pd.DataFrame(pairings).to_csv(D / "paired_controls.csv", index=False, float_format="%.8f")
    # Ranking under a fixed number of reviews and a fixed fraction of all words.
    rng = np.random.default_rng(332)
    orders = dict(
        longest=np.argsort(-w, kind="stable")[None, :],
        shortest=np.argsort(w, kind="stable")[None, :],
        random=rng.random((10000, len(w))).argsort(axis=1),
    )
    for a in arms:
        for k in (
            "prefix",
            "prefix_plus",
            "average",
            "average_plus",
            "surface",
            "surface_plus",
            "length",
        ):
            orders[a + "_" + k] = np.argsort(-scores[a, k], kind="stable")[None, :]
        orders[a + "_ratio"] = np.argsort(-scores[a, "prefix"] / w.clip(min=1), kind="stable")[
            None, :
        ]
    curves = []
    for name, order in orders.items():
        words = w[order].cumsum(axis=1)
        hits = y[order].cumsum(axis=1)
        for pct in range(1, 101):
            ends = (words * 100 <= pct * w.sum()).sum(1)
            found = np.where(ends > 0, hits[np.arange(len(ends)), ends - 1], 0).mean()
            cost = np.where(ends > 0, words[np.arange(len(ends)), ends - 1], 0).mean()
            curves.append(
                dict(
                    order=name,
                    pct=pct,
                    count_hits=hits[:, pct - 1].mean() if name != "random" else pct * y.mean(),
                    count_words=words[:, pct - 1].mean() if name != "random" else pct * w.mean(),
                    budget_hits=found,
                    budget_read=ends.mean(),
                    budget_words=cost,
                )
            )
    pd.DataFrame(curves).to_csv(D / "queues.csv", index=False, float_format="%.6f")
    for a in arms:
        table = m[m.training == a].set_index("model")
        for mod in ("surface", "lemma", "glove", "prefix", "chunks", "sentences", "average"):
            if mod not in table.index:
                continue
            b = table.loc[mod]
            plus = table.loc[mod + "_plus"]
            r = comp[(comp.training == a) & (comp.alternative == mod + "_plus")].iloc[0]
            print(
                a,
                mod,
                *(f"{k:.3f}" for k in (b.f1, plus.f1, r.delta, r.lo, r.hi, b.ap, plus.ap)),
                "top30",
                int(b.top_hits),
                int(plus.top_hits),
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--human-only", action="store_true")
    args = p.parse_args()
    run(["human"] if args.human_only else ["human", "weak"])
