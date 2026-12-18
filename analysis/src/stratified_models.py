"""Matched feature ablations on the single stratified evaluation group."""

import argparse
import csv
import gzip
import hashlib
import json
import re
import struct
import time
import unicodedata
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, cohen_kappa_score, roc_auc_score
from sklearn.preprocessing import StandardScaler, normalize as norm
from sklearn.svm import LinearSVC
from human_data import ROOT, OUT, ANNOTATION, STUDIES, SOURCES, human_rows, allocate
from training import normalize as lemmatize
from training import R1_PARAMS, GLOVE_TOKEN_PATTERN

DEST = ROOT / "outputs/08_stratified"
PRODUCTION = ROOT / "outputs/10_corpus"
SEARCH = ROOT / "outputs/11_extension"
SEED = 332
ORDER = {"A": "development", "B": "validation", "C": "evaluation"}
warnings.filterwarnings("error", category=ConvergenceWarning)


def text_key(t):
    return " ".join(unicodedata.normalize("NFKC", t).casefold().split())


def data():
    rows = human_rows()
    splits = allocate(rows)
    d = pd.DataFrame(rows).assign(fold=splits).set_index("review_id").sort_index()
    d["words"] = d.text.map(lambda t: len(re.findall(r"\w+", t)))
    d["chars"] = d.text.str.len()
    assert len(set(d.text.map(text_key))) == 300
    assert d.groupby("fold").useful.sum().to_list() == [31, 31, 30]
    return d


def prepare_reference(d):
    names = {}
    for k in range(1, 4):
        votes = {}
        for source in STUDIES:
            path = ANNOTATION / f"studies/{source}/main/returns/rater-{k}.json"
            items = json.loads(path.read_text())["answers"]
            votes.update({r["id"]: r.get("previous_label", r["label"]) for r in items})
        assert set(votes) == set(d.index)
        names[f"rater_{k}"] = [votes[j] for j in d.index]
    v = pd.DataFrame(names, index=d.index)
    assert (v.sum(1).ge(2) == d.majority).all()
    agreed = v.nunique(axis=1) == 1
    assert agreed.sum() == 214
    summary = []
    for name, df in [*d.groupby("fold"), ("all", d)]:
        idx = df.index
        a = v.loc[idx]
        summary.append(
            dict(
                role=ORDER.get(name, name),
                n=len(df),
                useful=df.useful.sum(),
                other=len(df) - df.useful.sum(),
                unanimous=agreed.loc[idx].sum(),
                words=df.words.sum(),
                **{
                    f"kappa_{i}{j}": cohen_kappa_score(a[f"rater_{i}"], a[f"rater_{j}"])
                    for i, j in [(1, 2), (1, 3), (2, 3)]
                },
            )
        )
    pd.DataFrame(summary).to_csv(DEST / "reference_summary.csv", index=False, float_format="%.6f")
    manifest = d[["fold", "useful", "words", "chars"]].copy().join(v)
    manifest["role"] = d.fold.map(ORDER)
    with gzip.open(ANNOTATION / "data/starfield.clean.jsonl.gz", "rt") as stream:
        rec = {
            t["id"]: int(t["recommended"]) for t in map(json.loads, stream) if t["id"] in d.index
        }
    manifest["recommended"] = [rec[k] for k in d.index]
    manifest.to_csv(DEST / "reference.csv")
    # A positive label and a high confidence score are separate fields.
    if not (SEARCH / "selection.json").exists():
        return
    locked = json.loads((SEARCH / "selection.json").read_text())["selected"]
    p = pd.read_csv(SEARCH / locked / "test.csv").set_index("id").sort_index()
    assert d[d.fold == "C"].index.tolist() == p.index.tolist() and p.gold.equals(
        d.loc[p.index, "useful"]
    )
    op = []
    for k in range(21):
        flag = p.prediction.eq(1) & p.confidence.ge(k)
        op.append(
            dict(
                floor=k,
                n=100,
                useful=p.gold.sum(),
                flags=flag.sum(),
                hits=p.gold[flag].sum(),
                words=d.loc[p.index[flag], "words"].sum(),
                total_words=d.loc[p.index, "words"].sum(),
            )
        )
    pd.DataFrame(op).to_csv(DEST / "thresholds.csv", index=False)


def matrix_glove(texts, folder):
    model = folder / "model.safetensors"
    vocab = folder / "vocab.json"
    for path, digest in [
        (vocab, "614fd4f9a1dc2862bad8406806c241e005707226dfaac8f5a4c1f1a44bde3eeb"),
        (model, "cee5f03734ac8206ee553740aa3e15b2f0dcf16787983eb83ac65a053696909e"),
    ]:
        with path.open("rb") as stream:
            h = hashlib.sha256()
            for chunk in iter(lambda: stream.read(8192 * 512), b""):
                h.update(chunk)
            assert h.hexdigest() == digest
    with model.open("rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        meta = json.loads(f.read(n))["vectors"]
    assert (
        meta["dtype"] == "F32" and meta["shape"] == [1291147, 300] and meta["data_offsets"][0] == 0
    )
    table = np.memmap(model, dtype="<f4", mode="r", offset=8 + n, shape=tuple(meta["shape"]))
    dictionary = json.loads(vocab.read_bytes())["tokens"]
    cv = CountVectorizer(lowercase=True, token_pattern=GLOVE_TOKEN_PATTERN, dtype=np.float32)
    counts = cv.fit_transform(texts)
    # The fixed lexicon is independent of document and label frequencies.
    terms = cv.get_feature_names_out()
    cols = [i for i, t in enumerate(terms) if t in dictionary]
    ids = np.array([dictionary[terms[i]] for i in cols])
    vec = counts[:, cols] @ np.asarray(table[ids])
    return norm(np.asarray(vec, dtype=np.float32))


def model_fit(kind, c, x, y, z):
    if kind == "lr":
        clf = LogisticRegression(
            C=c,
            class_weight="balanced",
            random_state=SEED,
            solver="liblinear",
            max_iter=5000,
            tol=1e-5,
        )
    else:
        clf = LinearSVC(
            C=c,
            class_weight="balanced",
            random_state=SEED,
            dual=sp.issparse(x),
            max_iter=15000,
            tol=1e-4,
        )
    clf.fit(x, y)
    assert np.max(clf.n_iter_) < clf.max_iter
    return clf.predict_proba(z)[:, 1] if kind == "lr" else clf.decision_function(z)


def append(X, L, scale):
    if not scale:
        return X
    block = (L * (scale / np.sqrt(2))).astype(X.dtype)
    return sp.hstack((X, block), format="csr") if sp.issparse(X) else np.hstack((X, block))


def variants(train, test, feature_pairs, regime, run_sensitivity=True):
    """Every paired comparison holds the training and evaluation IDs fixed."""
    y = train.useful.to_numpy()
    assert not set(train.index) & set(test.index)
    assert not set(train.text.map(text_key)) & set(test.text.map(text_key))
    scaler = StandardScaler().fit(np.log1p(train[["words", "chars"]]))
    L = scaler.transform(np.log1p(train[["words", "chars"]]))
    K = scaler.transform(np.log1p(test[["words", "chars"]]))
    z = test[["useful", "words", "chars"]].copy()
    edges = np.quantile(train.words, [0.25, 0.5, 0.75])
    z["word_band"] = np.searchsorted(edges, test.words, side="left") + 1
    output = DEST / (regime + "_scores.csv")
    z["length"] = model_fit("lr", 10, L, y, K)
    z["words_only"] = model_fit("lr", 10, L[:, :1], y, K[:, :1])
    print(regime, "n", len(y), "bands", edges, flush=True)
    for name, x, v in feature_pairs:
        assert x.shape[0] == len(train) and v.shape[0] == len(test)
        tasks = [("lr", 10, "", 0), ("lr", 10, "_plus", 1)]
        if name in ("surface", "glove", "prefix"):
            tasks += [("svm", 1, "_svm", 0), ("svm", 1, "_svm_plus", 1)]
        if run_sensitivity and name in ("surface", "prefix", "glove"):
            tasks += [("lr", 1, "_c1", 0), ("lr", 1, "_c1_plus", 1), ("lr", 10, "_light", 0.1)]
        for kind, c, suffix, weight in tasks:
            key = name + suffix
            start = time.time()
            z[key] = model_fit(kind, c, append(x, L, weight), y, append(v, K, weight))
            print(key, "seconds", round(time.time() - start, 2), flush=True)
        if name in ("surface", "prefix", "glove"):
            z[name + "_words"] = model_fit(
                "lr", 10, append(x, L[:, :1], np.sqrt(2)), y, append(v, K[:, :1], np.sqrt(2))
            )
        z.to_csv(output.with_suffix(".pending"), float_format="%.10f")
    for suffix in ("", "_plus", "_c1", "_c1_plus", "_light", "_words"):
        if "prefix" + suffix in z and "surface" + suffix in z:
            z["average" + suffix] = (z["prefix" + suffix] + z["surface" + suffix]) / 2
    assert np.isfinite(z.to_numpy()).all()
    z.to_csv(output, float_format="%.10f")
    output.with_suffix(".pending").unlink()
    return z


def sparse_pairs(train, test, min_df):
    for name, fn in [("surface", None), ("lemma", lemmatize)]:
        tok = TfidfVectorizer(**{**R1_PARAMS, "min_df": min_df})
        a, b = (train.text, test.text) if fn is None else (train.text.map(fn), test.text.map(fn))
        x = tok.fit_transform(a)
        z = tok.transform(b)
        print(name, "features", x.shape[1], flush=True)
        yield name, x, z
        del x, z, a, b, tok


def human(args, base):
    tr, te = base[base.fold != "C"], base[base.fold == "C"]
    vecs = np.load(args.human)
    assert list(vecs["ids"]) == list(base.index)
    idx = (base.fold == "C").to_numpy()

    def pairs():
        yield from sparse_pairs(tr, te, 1)
        for name in ("glove", "prefix", "chunks", "sentences"):
            v = matrix_glove(base.text, args.glove) if name == "glove" else vecs[name]
            yield name, v[~idx], v[idx]

    scores = variants(tr, te, pairs(), "human")
    prior = (
        pd.read_csv(OUT / "human_oof.csv")
        .query("seed==332 and fold=='C'")
        .set_index("review_id")
        .loc[te.index]
    )
    for key in ["length", "surface", "lemma", "prefix", "chunks", "sentences", "average"]:
        assert np.array_equal(prior[key] >= 0.5, scores[key] >= 0.5), key
    print("Unaugmented calls match the fixed partition.", flush=True)


def load_frame():
    with gzip.open(ANNOTATION / "data/starfield.clean.jsonl.gz", "rt") as stream:
        posts = [
            (r["id"], r["text"], r["recommended"], r["author_group"])
            for r in map(json.loads, stream)
        ]
    a = pd.DataFrame(posts, columns=["review_id", "text", "recommended", "author"]).set_index(
        "review_id"
    )
    assert a.index.is_unique and len(a) == a.author.nunique() == 118863
    a["words"] = a.text.map(lambda t: len(re.findall(r"\w+", t)))
    a["chars"] = a.text.str.len()
    return a


def cache_features(args, base):
    a = load_frame()
    assert (a.loc[base.index, "text"] == base.text).all()
    z = matrix_glove(a.text, args.glove)
    np.savez(args.features / "glove.npz", ids=a.index.to_numpy(dtype=str), vecs=z)
    k = a.text.map(text_key)
    overlap = k.isin(set(k.loc[base.index])) & ~a.index.isin(base.index)
    print(
        "Raw overlap",
        int(overlap.sum()),
        "eligible",
        len(a) - 300 - overlap.sum(),
        "GloVe",
        z.shape,
        flush=True,
    )


def weak(args, base):
    a = load_frame()
    assert (a.loc[base.index, "text"] == base.text).all()
    labels = pd.read_csv(PRODUCTION / "labels.csv").set_index("review_id")
    assert labels.index.is_unique and set(labels.index) == set(a.index) - set(base.index)
    assert (
        len(labels) == 118563
        and labels.label.isin([0, 1]).all()
        and labels.confidence.between(0, 20).all()
    )
    assert (
        hashlib.sha256((PRODUCTION / "labels.csv").read_bytes()).hexdigest()
        == json.loads((PRODUCTION / "summary.json").read_text())["labels_sha256"]
    )
    raw = a.loc[labels.index].join(labels.rename(columns={"label": "useful"}))
    mask = raw.text.map(text_key).isin(set(base.text.map(text_key)))
    tr = raw[~mask].copy()
    te = base[base.fold == "C"].copy()
    assert not set(tr.author) & set(a.loc[base.index, "author"])
    record = dict(
        incoming=len(raw),
        matched_text=int(mask.sum()),
        train=len(tr),
        positive=int(tr.useful.sum()),
        unique_text=tr.text.map(text_key).nunique(),
        all_words=int(raw.words.sum()),
        selected_words=int(raw.loc[raw.useful == 1, "words"].sum()),
        selected=int(raw.useful.sum()),
        recommended_selected=int(raw.loc[raw.useful == 1, "recommended"].sum()),
        at_max=int((raw.confidence == 20).sum()),
        below_15=int((raw.confidence < 15).sum()),
        min_confidence=int(raw.confidence.min()),
        zero_words=int(raw.words.eq(0).sum()),
    )
    raw.groupby(["confidence", "useful"]).agg(n=("words", "size"), words=("words", "sum")).to_csv(
        DEST / "distribution.csv"
    )
    idx = a.index.get_indexer(tr.index)
    ix = a.index.get_indexer(te.index)
    emb = np.load(args.human)
    bge = np.load(args.features / "corpus.npz")
    gl = np.load(args.features / "glove.npz")
    assert list(a.index) == list(gl["ids"]) == list(bge["ids"])
    b = bge["vectors"]
    lookup = bge["index"]
    v = b[lookup[a.index.get_indexer(base.index)]]
    sim = (v * emb["prefix"]).sum(1)
    record.update(gpu_cos_min=float(sim.min()), gpu_cos_mean=float(sim.mean()))
    assert np.min(sim) > 0.995
    (DEST / "training_pool.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record, flush=True)

    def pairs():
        yield from sparse_pairs(tr, te, 5)
        g = gl["vecs"]
        yield "glove", g[idx], g[ix]
        del g
        yield "prefix", b[lookup[idx]], b[lookup[ix]]

    variants(tr, te, pairs(), "weak")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run", choices=["human", "cache", "weak"])
    ap.add_argument("--features", type=Path, required=True)
    ap.add_argument("--glove", type=Path)
    args = ap.parse_args()
    args.human = args.features / "human.npz"
    DEST.mkdir(parents=True, exist_ok=True)
    d = data()
    if args.run == "human":
        prepare_reference(d)
        human(args, d)
    elif args.run == "cache":
        cache_features(args, d)
    else:
        weak(args, d)
