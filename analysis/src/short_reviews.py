"""Two-word sensitivity. Keep longer reviews on fixed folds while varying eligibility for short ones."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import average_precision_score
from stratified_models import (
    data,
    load_frame,
    text_key,
    DEST,
    PRODUCTION,
    model_fit,
    append,
    R1_PARAMS,
    ANNOTATION,
)
from stratified_evaluate import measure, paired, N

D = DEST / "short"


def summaries():
    a = load_frame()
    ref = data()
    assert set(ref.index) <= set(a.index)
    a["useful"] = ref.useful
    a["role"] = ref.fold.fillna("other").reindex(a.index, fill_value="other")
    a["bare_no"] = a.text.map(text_key).eq("no")
    a["band"] = np.minimum(a.words, 3)
    info = []
    for name, part in [("frame", a), ("human", a.loc[ref.index]), *a.groupby("role")]:
        for band, sub in part.groupby("band"):
            info.append(
                dict(
                    scope=name,
                    word_count=str(band) if band < 3 else "3+",
                    n=len(sub),
                    bare_no=sub.bare_no.sum(),
                    words=sub.words.sum(),
                    characters=sub.chars.sum(),
                    manually_coded=sub.useful.notna().sum(),
                    manual_positive=sub.useful.sum(min_count=1),
                )
            )
    counts = pd.DataFrame(info)
    counts.to_csv(D / "short_counts.csv", index=False)
    print(counts[counts.scope.isin(["frame", "human"])].to_string(index=False))
    assert sum(a.words <= 2) == 11945
    assert sum(ref.words <= 2) == 16 and ref.loc[ref.words <= 2, "useful"].sum() == 0


def human(folder):
    a = data()
    gold = a.useful.to_numpy()
    keep = a.words.to_numpy() > 2
    tr = a.fold.ne("C").to_numpy()
    te = ~tr
    assert sum(tr & keep) == 187 and sum(te & keep) == 97
    primary = pd.read_csv(DEST / "human_scores.csv").set_index("review_id").loc[a.index[te]]
    gl = np.load(folder / "glove.npz")
    idx = pd.Index(gl["ids"]).get_indexer(a.index)
    assert min(idx) >= 0
    enc = np.load(folder / "human.npz")
    assert np.array_equal(enc["ids"], a.index)
    results = []
    records = a.loc[te, ["useful", "words"]].copy()
    rng = np.random.default_rng(332)
    local = keep[te]
    target = gold[te][local]
    draw = np.hstack(
        [rng.choice(np.where(target == n)[0], size=(N, sum(target == n))) for n in [0, 1]]
    )
    fit = tr & keep
    L = np.log1p(a[["words", "chars"]].to_numpy())
    L = StandardScaler().fit(L[fit]).transform(L)
    terms = TfidfVectorizer(**{**R1_PARAMS, "min_df": 1}).fit(a.text[fit]).transform(a.text)
    scores = {"length": model_fit("lr", 10, L[fit], gold[fit], L[te])}
    for name, X in [
        ("surface", terms),
        ("prefix", enc["prefix"]),
        ("glove", gl["vecs"][idx]),
        ("sentences", enc["sentences"]),
    ]:
        for suffix, width in [("", 0), ("_plus", 1)]:
            M = append(X, L, width)
            scores[name + suffix] = model_fit("lr", 10, M[fit], gold[fit], M[te])
    for suffix in ("", "_plus"):
        scores["average" + suffix] = (scores["prefix" + suffix] + scores["surface" + suffix]) / 2
    for key, s in scores.items():
        original = primary[key].to_numpy()
        records[key] = s
        p = (original >= 0.5).astype(int)
        q = (s >= 0.5).astype(int)
        compare = paired(target, p[local], q[local], draw)
        for policy, mask, pred in [
            ("unfiltered", np.ones(len(p), bool), p),
            ("same_fit_long_test", local, p),
            ("drop_both", local, q),
            ("drop_train_auto_negative", np.ones(len(p), bool), q * local),
        ]:
            result = measure(gold[te][mask], pred[mask])
            results.append(dict(model=key, policy=policy, test_n=mask.sum(), **result, **compare))
    s = pd.DataFrame(results)
    s.to_csv(D / "human_policy.csv", index=False, float_format="%.9f")
    records.to_csv(D / "human_refit.csv", float_format="%.10f")
    print(s.pivot(index="model", columns="policy", values="f1").round(4).to_string())


def sensitivity(folder):
    from human_data import human_rows, allocate

    a = data()
    obs = human_rows()
    pred = pd.read_csv(DEST / "stability_predictions.csv")
    enc = np.load(folder / "human.npz")
    gl = np.load(folder / "glove.npz")
    pos = pd.Index(gl["ids"]).get_indexer(a.index)
    assert min(pos) >= 0 and np.array_equal(a.index, enc["ids"])
    lookup = {"prefix": enc["prefix"], "glove": gl["vecs"][pos], "sentences": enc["sentences"]}
    gold = a.useful.to_numpy()
    keep = a.words.to_numpy() > 2
    results = []
    details = []
    for seed in range(332, 352):
        role = np.array(allocate(obs, seed))
        prior = pred[pred.seed == seed].set_index("review_id").loc[a.index]
        assert np.array_equal(role, prior.fold)
        runs = []
        for fold in "ABC":
            tr = (role != fold) & keep
            te = (role == fold) & keep
            L = np.log1p(a[["words", "chars"]].to_numpy())
            L = StandardScaler().fit(L[tr]).transform(L)
            X = TfidfVectorizer(**{**R1_PARAMS, "min_df": 1}).fit(a.text[tr]).transform(a.text)
            scores = {}
            for name, f in [("surface", X), *lookup.items()]:
                for suffix, width in [("", 0), ("_plus", 1)]:
                    u = append(f, L, width)
                    scores[name + suffix] = model_fit("lr", 10, u[tr], gold[tr], u[te])
            for suffix in ("", "_plus"):
                scores["average" + suffix] = (
                    scores["prefix" + suffix] + scores["surface" + suffix]
                ) / 2
            runs.append(
                pd.DataFrame(
                    dict(seed=seed, fold=fold, review_id=a.index[te], useful=gold[te], **scores)
                )
            )
        new = pd.concat(runs).set_index("review_id").sort_index()
        assert len(new) == 284 and new.useful.sum() == 92 and new.index.equals(a.index[keep])
        details.append(new.reset_index())
        for k in scores:
            before = measure(gold[keep], (prior.loc[new.index, k].to_numpy() >= 0.5).astype(int))
            after = measure(gold[keep], (new[k].to_numpy() >= 0.5).astype(int))
            results.append(
                dict(
                    seed=seed,
                    model=k,
                    f1_all=before["f1"],
                    f1_filtered=after["f1"],
                    difference=after["f1"] - before["f1"],
                    improved=after["f1"] > before["f1"],
                )
            )
    pd.concat(details).to_csv(D / "long_predictions.csv", index=False, float_format="%.10f")
    res = pd.DataFrame(results)
    res.to_csv(D / "long_stability.csv", index=False, float_format="%.9f")
    avg = res.groupby("model").agg(
        baseline=("f1_all", "mean"),
        drop=("f1_filtered", "mean"),
        delta=("difference", "mean"),
        minimum=("difference", "min"),
        maximum=("difference", "max"),
        improved=("improved", "sum"),
    )
    avg.to_csv(D / "long_stability_summary.csv", float_format="%.9f")
    print(avg.round(4).to_string())


def short_split(a, seed, policy):
    normalized = a.key
    inputs = (
        normalized.where(a.words > 2, "short:" + a.index.to_series())
        if policy == "individual"
        else normalized
    )
    h = inputs.map(
        lambda t: int.from_bytes(
            hashlib.sha256(f"temporal|{seed}|{t}".encode()).digest()[:8], "big"
        )
        / 2**64
    )
    return np.select(
        [a.posted >= "2026-06-12", a.posted >= "2025-01-01", h < 0.70, h < 0.85],
        ["current", "later", "train", "validation"],
        default="test",
    )


def corpus(folder):
    # No human evaluation in this diagnostic. It includes all 118,563 nonhuman IDs, so that
    # short phrases with a human counterpart, such as 'no', remain observable in the study.
    a = load_frame()
    a["position"] = np.arange(len(a))
    a["key"] = a.text.map(text_key)
    with gzip.open(ANNOTATION / "data/starfield.clean.jsonl.gz", "rt") as f:
        a["posted"] = pd.Series({r["id"]: r["posted"] for r in map(json.loads, f)})
    a = a.drop(index=data().index)
    source = PRODUCTION / "labels.csv"
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == json.loads((PRODUCTION / "summary.json").read_text())["labels_sha256"]
    )
    q = pd.read_csv(source).set_index("review_id")
    assert q.index.is_unique and set(q.index) == set(a.index)
    a = a.join(q)
    y = a.label.to_numpy().astype(int)
    keep = a.words.to_numpy() > 2
    no = a.key.eq("no").to_numpy()
    bge = np.load(folder / "corpus.npz")
    assert (bge["ids"][a.position] == a.index).all()
    X = bge["vectors"][bge["index"][a.position]]
    by_size = (
        a.assign(band=np.minimum(a.words, 3))
        .groupby("band")
        .agg(posts=("words", "size"), positive=("label", "sum"), words=("words", "sum"))
    )
    by_size.to_csv(D / "automatic_by_size.csv")
    print(by_size, flush=True)
    out = []
    counts = []
    for seed in range(3):
        baseline = short_split(a, seed, "group")
        for policy in ("individual", "group", "drop"):
            role = short_split(a, seed, policy)
            assert (role[keep] == baseline[keep]).all()
            for g in ("train", "validation", "test", "later", "current"):
                ids = role == g
                counts.append(
                    dict(
                        seed=seed,
                        policy=policy,
                        role=g,
                        n=sum(ids & keep) if policy == "drop" else sum(ids),
                        short=0 if policy == "drop" else sum(ids & ~keep),
                        bare_no=0 if policy == "drop" else sum(ids & no),
                    )
                )
            tr = role == "train"
            if policy == "drop":
                tr &= keep
            test = (role == "test") & keep
            ev = test | (role == "later") | (role == "current") | ((role == "test") & ~keep)
            L = np.log1p(a[["words", "chars"]].to_numpy())
            L = StandardScaler().fit(L[tr]).transform(L)
            tf = TfidfVectorizer(**R1_PARAMS).fit(a.text[tr]).transform(a.text)
            scores = {"length": model_fit("lr", 10, L[tr], y[tr], L[ev])}
            for name, matrix in [("surface", tf), ("prefix", X)]:
                for suffix, width in [("", 0), ("_plus", 1)]:
                    mat = append(matrix, L, width)
                    scores[name + suffix] = model_fit("lr", 10, mat[tr], y[tr], mat[ev])
            for s in ("", "_plus"):
                scores["average" + s] = (scores["prefix" + s] + scores["surface" + s]) / 2
            predictions = a.loc[ev, ["words", "label"]].assign(
                period=role[ev], bare_no=no[ev], **scores
            )
            predictions.to_csv(
                D / f"short_{policy}_{seed}.csv.gz",
                float_format="%.10f",
                compression={"method": "gzip", "mtime": 0},
            )
            for k, S in scores.items():
                p = (S >= 0.5).astype(int)
                if policy == "drop":
                    p *= keep[ev]
                for period, subset in [
                    ("test", role == "test"),
                    ("later", role == "later"),
                    ("current", role == "current"),
                ]:
                    for group, block in [
                        ("long", keep),
                        ("incoming", np.ones(len(keep), bool)),
                        ("short", ~keep),
                        ("bare_no", no),
                    ]:
                        index = (subset & block)[ev]
                        if not sum(index):
                            continue
                        target = y[ev][index]
                        row = measure(target, p[index])
                        out.append(
                            dict(
                                seed=seed,
                                policy=policy,
                                model=k,
                                period=period,
                                group=group,
                                n=sum(index),
                                useful=target.sum(),
                                **row,
                            )
                        )
            print("Saved", seed, policy, flush=True)
            pd.DataFrame(out).to_csv(D / "corpus_policy.csv", index=False, float_format="%.9f")
            pd.DataFrame(counts).to_csv(D / "corpus_split_sizes.csv", index=False)
    pd.DataFrame(out).groupby(["policy", "model", "period", "group"])[
        ["n", "read", "useful", "tp", "fp", "fn", "f1"]
    ].mean().to_csv(D / "corpus_policy_means.csv", float_format="%.8f")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["human", "corpus"])
    p.add_argument("--features", type=Path, required=True)
    args = p.parse_args()
    D.mkdir(exist_ok=True, parents=True)
    if args.action == "human":
        summaries()
        human(args.features)
        sensitivity(args.features)
    else:
        corpus(args.features)
