"""Check the validation-selected period classifier on the separate human evaluation IDs."""

from pathlib import Path
import argparse, json, hashlib
import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import average_precision_score
from stratified_models import (
    DEST as D,
    PRODUCTION,
    load_frame,
    model_fit,
    R1_PARAMS,
    append,
    lemmatize,
)
from stratified_evaluate import measure, paired, N
from human_data import ROOT


def run(folder):
    primary = (
        pd.read_csv(D / "period_selected.csv").query("seed==0 and period=='validation'").iloc[0]
    )
    m = primary.model
    print("Validation winner", m, primary.f1, flush=True)
    source = PRODUCTION / "labels.csv"
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == json.loads((PRODUCTION / "summary.json").read_text())["labels_sha256"]
    )
    labels = pd.read_csv(source, index_col="review_id")
    roles = pd.read_csv(D / "period_roles.csv.gz", index_col="review_id")
    ref = pd.read_csv(D / "reference.csv", index_col="review_id").sort_index()
    assert not set(ref.index) & set(roles.index)
    te = ref.query("fold=='C'")
    fit = roles[roles.s0 == "train"].index
    held = roles[roles.s0 != "train"].index
    saved = pd.read_csv(D / "period_scores_0.csv.gz", index_col="review_id").loc[held]
    assert len(fit) == 74932 and len(te) == 100 and len(roles) == 117603
    keys = fit.append(held).append(te.index)
    assert keys.is_unique
    data = load_frame()
    pos = data.index.get_indexer(keys)
    assert min(pos) >= 0
    frame = data.loc[keys]
    y = labels.loc[fit, "label"].to_numpy()
    n = len(y)
    L = np.log1p(frame[["words", "chars"]].to_numpy())
    L = StandardScaler().fit(L[:n]).transform(L)

    def transform(name):
        if name == "length":
            return L
        if name in ("surface", "lemma"):
            vec = TfidfVectorizer(**R1_PARAMS)
            texts = frame.text if name == "surface" else frame.text.map(lemmatize)
            return vec.fit(texts.iloc[:n]).transform(texts)
        if name in ("glove", "prefix"):
            v = np.load(folder / ("glove.npz" if name == "glove" else "corpus.npz"))
            assert np.array_equal(v["ids"][pos], keys)
            return v["vecs"][pos] if name == "glove" else v["vectors"][v["index"][pos]]
        raise ValueError(name)

    kind = "svm" if "_svm" in m else "lr"
    base = m.split("_")[0]
    names = ["surface", "prefix"] if base == "average" else [base]
    calls = []
    for name in names:
        block = transform(name)
        X = append(block, L, int(m.endswith("_plus")))
        score = model_fit(kind, 1 if kind == "svm" else 10, X[:n], y, X[n:])
        calls.append(score)
        del X, block
    z = np.mean(calls, axis=0)
    diff = float(np.max(abs(z[: len(held)] - saved[m].to_numpy())))
    assert diff < 1e-5, diff
    cut = 0 if kind == "svm" else 0.5
    assert np.array_equal(z[: len(held)] >= cut, saved[m] >= cut)
    s = z[len(held) :]
    yt = te.useful.to_numpy()
    pred = (s >= cut).astype(int)
    search = ROOT / "outputs/11_extension"
    prompt = json.loads((search / "selection.json").read_text())["selected"]
    teacher = pd.read_csv(search / prompt / "test.csv", index_col="id").loc[te.index]
    assert (teacher.gold == te.useful).all()
    rng = np.random.default_rng(332)
    draw = np.hstack([rng.choice(np.flatnonzero(yt == n), size=(N, sum(yt == n))) for n in (0, 1)])
    summary = dict(
        model=m,
        train_n=len(fit),
        checked_predictions=len(held),
        max_abs_diff=diff,
        **measure(yt, pred),
        ap=average_precision_score(yt, s),
        **paired(yt, teacher.prediction.to_numpy(), pred, draw),
    )
    out = D / "deployment"
    print(summary)
    pd.DataFrame([summary]).to_csv(out / "primary_human.csv", index=False)
    results = te[["useful", "words"]].assign(score=s, prediction=pred, prompt=teacher.prediction)
    results.to_csv(out / "primary_human_scores.csv")
    rows = []
    for k in (5, 10, 20, 30, 40):
        for name, col in [("deployed", s), ("longest", te.words.to_numpy())]:
            q = np.argsort(-col, kind="stable")[:k]
            rows.append(
                dict(model=name, read=k, hits=int(yt[q].sum()), words=int(te.words.iloc[q].sum()))
            )
    pd.DataFrame(rows).to_csv(out / "primary_human_quotas.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, required=True)
    run(parser.parse_args().features)
