"""Recompute prompt comparisons on the fixed human test and confidence diagnostics on the pooled reference."""

import json
from math import sqrt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from scipy.stats import norm
from stratified_evaluate import ROOT, D, OUT, N, measure, paired, distributions


def wilson(hit, n):
    z = norm.ppf(0.975)
    mid = (hit + z * z / 2) / (n + z * z)
    half = z * sqrt((hit * (n - hit) / n + z * z / 4)) / (n + z * z)
    return mid - half, mid + half


def compare():
    s = ROOT / "outputs/11_extension"
    winner = json.loads((s / "selection.json").read_text())["selected"]
    ref = pd.read_csv(D / "reference.csv").set_index("review_id").sort_index()
    p = pd.read_csv(s / winner / "test.csv").set_index("id").sort_index()
    assert p.index.equals(ref.index[ref.fold == "C"])
    gold = p.gold.to_numpy()
    rng = np.random.default_rng(332)
    draw = np.hstack([rng.choice(np.where(gold == n)[0], size=(N, sum(gold == n))) for n in [0, 1]])
    base = pd.read_csv(OUT / "prompt/v01/test.csv").set_index("id").loc[p.index]
    assert base.gold.equals(p.gold) and p.gold.equals(ref.loc[p.index, "useful"])
    pred = p.prediction.to_numpy()
    estimates = []
    for name, pr in [
        ("codebook", base.prediction.to_numpy()),
        ("selected", pred),
        ("maximum_only", pred * p.confidence.eq(20).to_numpy()),
    ]:
        m = measure(gold, pr)
        estimates.append(
            dict(
                method=name,
                **m,
                precision_interval=wilson(m["tp"], m["read"]),
                recall_interval=wilson(m["tp"], gold.sum()),
                f1_interval=np.quantile(distributions(gold, pr, draw), [0.025, 0.975]).tolist(),
            )
        )
    compar = paired(gold, base.prediction.to_numpy(), pred, draw)
    obj = dict(estimates=estimates, difference=compar)
    (s / "test_uncertainty.json").write_text(json.dumps(obj, indent=2, default=float) + "\n")
    print(obj)
    reports = []
    conditions = []
    for name in ["original", "v01", "scale100"]:
        whole = (
            pd.concat(
                [
                    pd.read_csv(OUT / "prompt" / name / (split + ".csv"))
                    for split in ["development", "validation", "test"]
                ]
            )
            .set_index("id")
            .sort_index()
        )
        assert whole.index.equals(ref.index) and whole.gold.equals(ref.useful)
        hit = (whole.gold == whole.prediction).to_numpy().astype(int)
        conf = whole.confidence.to_numpy()
        conditions.append((hit, conf))
        reports.append(
            dict(
                condition=name,
                low=conf.min(),
                high=conf.max(),
                ceiling=(conf == conf.max()).sum(),
                errors=sum(1 - hit),
                auc=roc_auc_score(hit, conf),
                changes=sum(hit != conditions[0][0]),
                **measure(whole.gold.to_numpy(), whole.prediction.to_numpy()),
            )
        )
    pd.DataFrame(reports).to_csv(s / "scale_check.csv", index=False, float_format="%.9f")
    idx = np.random.default_rng(332).integers(0, len(ref), (N, len(ref)))

    def auc(a, b):
        # Pair-count AUC from within-score counts and lower-score wrong predictions.
        _, groups = np.unique(b, return_inverse=True)
        pos = np.stack(
            [np.sum(((groups == k) * a)[idx], axis=1) for k in range(groups.max() + 1)], axis=1
        )
        neg = np.stack(
            [np.sum(((groups == k) * (1 - a))[idx], axis=1) for k in range(groups.max() + 1)],
            axis=1,
        )
        return ((neg.cumsum(1) - neg / 2) * pos).sum(1) / (pos.sum(1) * neg.sum(1))

    diff = auc(*conditions[2]) - auc(*conditions[1])
    ci = dict(
        auc_difference=reports[2]["auc"] - reports[1]["auc"],
        lo=np.percentile(diff, 2.5),
        hi=np.percentile(diff, 97.5),
        n=N,
    )
    (s / "scale_interval.json").write_text(json.dumps(ci, indent=2) + "\n")
    print(ci)


if __name__ == "__main__":
    compare()
