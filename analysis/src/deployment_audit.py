"""Evaluate reading quotas, validation-fixed cutoffs, subgroups, complementary errors and topic windows."""

import argparse
import json
import gzip
import math
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from sklearn.metrics import precision_recall_curve, average_precision_score
from human_data import ROOT, ANNOTATION
from training import playtime_bucket, patch_window
from stratified_evaluate import D, measure
from stratified_models import load_frame, model_fit, append, R1_PARAMS
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
import scipy.sparse as sp

OUT = D / "deployment"


def budgets(y, z, w, keys):
    ids = np.lexsort((keys, -z))
    for tag, k in [
        ("100", min(100, len(y))),
        *[(str(k) + "%", math.ceil(k * len(y) / 100)) for k in [5, 10, 20, 30, 40]],
        ("R", int(y.sum())),
    ]:
        if k == 0:
            continue
        take = ids[:k]
        hits = int(y[take].sum())
        cutoff = z[take[-1]]
        above = z > cutoff
        tied = z == cutoff
        exp = y[above].sum() + (k - above.sum()) * y[tied].mean()
        yield dict(
            quota=tag,
            n=len(y),
            k=k,
            hits=hits,
            positives=int(y.sum()),
            precision=hits / k,
            recall=hits / y.sum(),
            lift=(hits / k) / y.mean(),
            word_share=w[take].sum() / w.sum(),
            tied=sum(tied),
            expected_random_tie_hits=exp,
        )


def get_thresholds(y, z, default):
    p, r, thresholds = precision_recall_curve(y, z)
    f = 2 * p[:-1] * r[:-1] / np.maximum(p[:-1] + r[:-1], 1e-12)
    cut = dict(default=default, max_f1=thresholds[f.argmax()])
    ids = np.where(p[:-1] >= 0.90)[0]
    if len(ids):
        cut["precision90"] = thresholds[ids[r[ids].argmax()]]
    return cut


def metrics(y, x):
    r = measure(y, x.astype(int))
    r["fpr"] = r["fp"] / max(1, r["fp"] + r["tn"])
    return dict(n=len(y), rate=y.mean(), **r)


def meta():
    with gzip.open(ANNOTATION / "data/starfield.clean.jsonl.gz", "rt") as f:
        tb = pd.DataFrame(
            [
                (r["id"], r["posted"], r["updated"], r["playtime_minutes"], r["recommended"])
                for r in map(json.loads, f)
            ],
            columns=["review_id", "posted", "updated", "minutes", "recommended"],
        ).set_index("review_id")
    tb["hours"] = tb.minutes / 60
    tb["playtime"] = playtime_bucket(tb.minutes)
    tb["patch"] = patch_window(tb.posted, major_only=True)
    tb.loc[tb.posted >= "2026-06-12", "patch"] = "1.16.244+"
    return tb


def timed_review():
    a = meta()
    x = (
        a.groupby("posted")
        .agg(n=("minutes", "size"), recommend=("recommended", "sum"))
        .reset_index()
    )
    x.to_csv(OUT / "daily.csv", index=False)
    print("First 30 days", x.iloc[:30].n.sum(), len(x), x.iloc[0].n)
    assert (
        x.iloc[0].posted == "2023-09-06"
        and x.iloc[0].n == 16388
        and x[x.posted < "2023-10-06"].n.sum() == 60426
    )
    ref = pd.read_csv(D / "reference.csv", index_col="review_id")
    assert sum(ref.useful * ref.recommended) == 35
    sample = ref.join(a[["posted", "updated"]])
    sample["period"] = np.select(
        [sample.posted >= "2026-06-12", sample.posted >= "2025-01-01"],
        ["current", "later"],
        default="early",
    )
    sample["year"] = sample.posted.str[:4]
    sample["votes"] = sample[["rater_1", "rater_2", "rater_3"]].sum(axis=1)
    pd.crosstab(sample.votes, sample.useful).to_csv(OUT / "reconciliation.csv")
    pd.crosstab([sample.period, sample.year], sample.fold).to_csv(OUT / "manual_coverage.csv")
    assert sum(sample.period == "current") == 4
    assert sum((sample.votes >= 2) != sample.useful) == 18
    t = pd.read_csv(D / "human_scores.csv", index_col="review_id").sort_index()
    y = t.useful.to_numpy()
    w = t.words.to_numpy()
    rows = []
    for name in [
        "length",
        "surface",
        "surface_plus",
        "prefix",
        "prefix_plus",
        "average",
        "average_plus",
        "glove",
        "sentences",
        "longest",
    ]:
        z = w if name == "longest" else t[name].to_numpy()
        rows.extend(dict(model=name, **r) for r in budgets(y, z, w, t.index.to_numpy()))
    pd.DataFrame(rows).to_csv(OUT / "human_quotas.csv", index=False, float_format="%.9f")
    src = ROOT / "outputs/11_extension"
    chosen = json.loads((src / "selection.json").read_text())["selected"]
    p = pd.read_csv(src / chosen / "test.csv", index_col="id").loc[t.index]
    flags = p[p.prediction == 1]
    rows = []
    for kind, n in [("all", 100), ("positive", len(flags))]:
        for pct in (5, 10, 20, 30, 40, 50, 75, 100):
            size = min(math.ceil(n * pct / 100), len(flags))
            at = flags.confidence.nlargest(size).min()
            high = flags[flags.confidence > at]
            tied = flags[flags.confidence == at]
            count = size - len(high)
            exp = high.gold.sum() + count * tied.gold.mean()
            rows.append(
                dict(
                    denominator=kind,
                    percent=pct,
                    read=size,
                    cutoff=at,
                    tied=len(tied),
                    expected_hits=exp,
                    low=high.gold.sum() + max(0, count - (1 - tied.gold).sum()),
                    high=high.gold.sum() + min(count, tied.gold.sum()),
                    precision=exp / size,
                    recall=exp / 30,
                    expected_words=t.loc[high.index, "words"].sum()
                    + count * t.loc[tied.index, "words"].mean(),
                )
            )
    pd.DataFrame(rows).to_csv(OUT / "confidence_quotas.csv", index=False, float_format="%.8f")
    print(
        pd.read_csv(OUT / "human_quotas.csv")
        .query("model=='prefix'")
        .round(4)
        .to_string(index=False)
    )


def compare():
    a = meta()
    results = []
    operating = []
    groups = []
    overlap = []
    errors = []
    constants = []
    for seed in range(3):
        t = pd.read_csv(D / f"period_scores_{seed}.csv.gz", index_col="review_id").sort_index()
        names = t.columns[6:].tolist()
        assert len(names) == 19
        best = (
            pd.read_csv(D / "period_selected.csv")
            .query("period=='validation' and seed==@seed")
            .iloc[0]
            .model
        )
        t = t.join(a, validate="one_to_one")
        assert t.posted.notna().all()
        t["certainty"] = pd.cut(t.confidence, [-1, 17, 19, 20], labels=["0-17", "18-19", "20"])
        t["length_band"] = pd.cut(
            t.words,
            [-1, 2, 10, 30, 100, 300, np.inf],
            labels=["0-2", "3-10", "11-30", "31-100", "101-300", "301+"],
        )
        val = t[t.period == "validation"]
        settings = {
            m: get_thresholds(val.label.to_numpy(), val[m].to_numpy(), 0 if "_svm" in m else 0.5)
            for m in names
        }
        for period in ("validation", "test", "later", "current"):
            sub = t[t.period == period].copy()
            y = sub.label.to_numpy()
            w = sub.words.to_numpy()
            for baseline in (0, 1):
                constants.append(
                    dict(
                        seed=seed,
                        period=period,
                        constant=baseline,
                        **metrics(y, np.full_like(y, baseline)),
                    )
                )
            for m in names:
                z = sub[m].to_numpy()
                key = dict(seed=seed, period=period, model=m, chosen=m == best)
                results.extend(dict(**key, **r) for r in budgets(y, z, w, sub.index.to_numpy()))
                for policy, cut in settings[m].items():
                    operating.append(dict(**key, threshold=policy, cut=cut, **metrics(y, z >= cut)))
            for suffix in ("", "_plus"):
                u = sub["surface" + suffix].ge(0.5).to_numpy() != y
                v = sub["prefix" + suffix].ge(0.5).to_numpy() != y
                e = sub["average" + suffix].ge(0.5).to_numpy() != y
                overlap.append(
                    dict(
                        seed=seed,
                        period=period,
                        length=bool(suffix),
                        n=len(y),
                        lexical=sum(u),
                        context=sum(v),
                        both=sum(u & v),
                        average=sum(e),
                        fixed=sum(u & ~e),
                        introduced=sum(~u & e),
                        wins_on_disagreement=sum((u != v) & (~e)),
                        disagree=sum(u != v),
                    )
                )
            for m in dict.fromkeys((best, "surface", "prefix", "average", "length")):
                cut = 0 if "_svm" in m else 0.5
                pred = sub[m].ge(cut).to_numpy()
                sub["error"] = np.select(
                    [(y == 1) & pred, (y == 1) & ~pred, (y == 0) & pred],
                    ["TP", "FN", "FP"],
                    default="TN",
                )
                for e, g in sub.groupby("error"):
                    errors.append(
                        dict(
                            seed=seed,
                            period=period,
                            model=m,
                            outcome=e,
                            n=len(g),
                            median_words=g.words.median(),
                            recommend=g.recommended.mean(),
                            ceiling=g.confidence.eq(20).mean(),
                            median_hours=g.hours.median(),
                        )
                    )
                for column in ("recommended", "playtime", "certainty", "length_band", "patch"):
                    for group, g in sub.groupby(column, observed=True):
                        groups.append(
                            dict(
                                seed=seed,
                                period=period,
                                model=m,
                                variable=column,
                                group=group,
                                words=g.words.median(),
                                **metrics(g.label.to_numpy(), g[m].to_numpy() >= cut),
                            )
                        )
    for name, rows in [
        ("budgets", results),
        ("operating", operating),
        ("groups", groups),
        ("complementarity", overlap),
        ("errors", errors),
        ("baselines", constants),
    ]:
        pd.DataFrame(rows).to_csv(OUT / (name + ".csv"), index=False, float_format="%.9f")


def topics():
    times = meta()
    queue = pd.read_csv(D / "topic_assignments.csv", index_col="review_id").join(times)
    assert queue.patch.notna().all()
    dates = {
        "1.14.70": "2025-01-01",
        "1.15.216": "2025-05-22",
        "1.16.236": "2026-04-07",
        "1.16.244+": "2026-06-12",
    }
    assert set(queue.patch) == set(dates)
    b = pd.crosstab(queue.topic, queue.patch).reindex(columns=list(dates))
    b.to_csv(OUT / "topic_counts.csv")
    (b / b.sum()).to_csv(OUT / "topic_shares.csv", float_format="%.9f")
    (
        b.div(
            times[times.posted >= "2025-01-01"]
            .loc[
                pd.read_csv(D / "period_roles.csv.gz", index_col="review_id")
                .query("s0 in ['later','current']")
                .index
            ]
            .patch.value_counts(),
            axis=1,
        )
    ).to_csv(OUT / "topic_per_incoming.csv", float_format="%.9f")
    pd.crosstab(queue.topic, queue.playtime).to_csv(OUT / "topic_playtime.csv")
    x, p, dof, ex = chi2_contingency(b)
    n = b.to_numpy().sum()
    report = dict(
        n=int(n),
        chi_squared=x,
        df=dof,
        p=p,
        cramers_v=np.sqrt(x / (n * min(b.shape[0] - 1, b.shape[1] - 1))),
        expected_min=ex.min(),
        small_cells=int((ex < 5).sum()),
        caution="Conditional descriptive association. Unequal windows, repeated phrases and estimated cluster membership.",
    )
    (OUT / "topic_association.json").write_text(json.dumps(report, indent=2) + "\n")
    print(b.to_string(), report)


def joint(folder):
    a = pd.read_csv(folder / "period_meta.csv", index_col="review_id")
    labels = pd.read_csv(ROOT / "outputs/10_corpus/labels.csv", index_col="review_id")
    a = a.join(labels, validate="one_to_one")
    base = load_frame().loc[a.index]
    enc = np.load(folder / "corpus.npz")
    pos = a.position.to_numpy()
    assert np.array_equal(enc["ids"][pos], a.index)
    bge = enc["vectors"][enc["index"][pos]]
    tr = a.s0.eq("train").to_numpy()
    y = a.label.to_numpy().astype(int)
    vec = TfidfVectorizer(**R1_PARAMS).fit(base.text[tr])
    x = vec.transform(base.text)
    model = LogisticRegression(
        C=10, class_weight="balanced", solver="liblinear", max_iter=5000, tol=1e-5, random_state=332
    ).fit(x[tr], y[tr])
    terms = vec.get_feature_names_out()
    coeff = model.coef_[0]
    order = np.argsort(coeff)
    ids = np.unique(
        np.r_[
            order[:75],
            order[-75:],
            [
                i
                for i, t in enumerate(terms)
                if t
                in (
                    "crash",
                    "no crashes",
                    "crashes",
                    "no crash",
                    "loading screens",
                    "fps",
                    "slow",
                    "freezes",
                )
            ],
        ]
    )
    pd.DataFrame(dict(term=terms[ids], coefficient=coeff[ids])).sort_values(
        "coefficient", ascending=False
    ).to_csv(OUT / "lexical_coefficients.csv", index=False)
    pred = pd.read_csv(D / "period_scores_0.csv.gz", index_col="review_id").loc[a.index[~tr]]
    assert np.max(abs(model.predict_proba(x[~tr])[:, 1] - pred.surface)) < 1e-4
    m = sp.hstack((x, sp.csr_matrix(bge)), format="csr")
    z = model_fit("lr", 10, m[tr], y[tr], m[~tr])
    pred["concatenation"] = z
    rows = []
    for period, p in pred.groupby("period"):
        for name in ["surface", "prefix", "average", "concatenation"]:
            rows.append(
                dict(
                    model=name,
                    period=period,
                    ap=average_precision_score(p.label, p[name]),
                    **metrics(p.label.to_numpy(), p[name].to_numpy() >= 0.5),
                )
            )
    pd.DataFrame(rows).to_csv(OUT / "joint_model.csv", index=False, float_format="%.9f")
    pred[["label", "period", "concatenation"]].to_csv(
        OUT / "joint_scores.csv.gz",
        float_format="%.10f",
        compression={"method": "gzip", "mtime": 0},
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("action", choices=["human", "period", "joint", "topics"])
    a.add_argument("--features", type=Path)
    args = a.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.action == "human":
        timed_review()
    if args.action == "period":
        compare()
    if args.action == "joint":
        joint(args.features)
    if args.action == "topics":
        topics()
