"""Inspect the queue from the primary period model and project the same topic basis forward."""

import json
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.metrics import adjusted_rand_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.feature_extraction.text import TfidfVectorizer
from period_models import get_posts
from stratified_models import DEST
from topic_model import K_GRID, TOPIC_TOKEN_PATTERN, STOPWORDS, npmi_coherence, fit_nmf, assign


def assignments(nmf, X, cut=0.20):
    # An NMF topic can be rescaled by multiplying one column of W and dividing
    # the corresponding row of H. Measure each topic's share of fitted term mass.
    weights = nmf.transform(X) * nmf.components_.sum(1)[None, :]
    return assign(weights, cut)


def run():
    from pathlib import Path

    base = get_posts()
    z = pd.read_csv(DEST / "period_scores_0.csv.gz", index_col="review_id")
    chosen = (
        pd.read_csv(DEST / "period_selected.csv")
        .query("seed==0 and period=='validation'")
        .iloc[0]
        .model
    )
    cut = 0 if "_svm" in chosen else 0.5
    queue = z[z[chosen].ge(cut) & z.period.isin(["later", "current"])].copy()
    queue = queue.join(base[["posted", "text", "minutes", "recommended"]]).sort_index()
    assert queue.text.notna().all()
    a = queue.period.eq("later").to_numpy()
    vec = TfidfVectorizer(
        lowercase=True,
        token_pattern=TOPIC_TOKEN_PATTERN,
        stop_words=STOPWORDS,
        ngram_range=(1, 2),
        min_df=5,
        max_df=0.5,
        sublinear_tf=True,
    )
    x = vec.fit_transform(queue.text[a])
    allx = vec.transform(queue.text)
    terms = vec.get_feature_names_out()
    flags = (x > 0).astype(float).tocsc()
    models = {}
    results = []
    for k in K_GRID:
        m = fit_nmf(x, k)
        assert m.n_iter_ < 1000
        coh = npmi_coherence(m.components_, flags)
        assert np.isfinite(coh).all()
        models[k] = (m, coh)
        results.append(
            dict(
                k=k,
                mean_npmi=coh.mean(),
                min_npmi=coh.min(),
                max_npmi=coh.max(),
                iterations=m.n_iter_,
            )
        )
    sel = pd.DataFrame(results)
    sel.to_csv(DEST / "topic_search.csv", index=False, float_format="%.8f")
    k = int(sel.loc[sel.mean_npmi.idxmax(), "k"])
    nmf, coh = models[k]
    topic, share, second = assignments(nmf, allx)
    queue["topic"] = topic
    queue["share"] = share
    queue["alternate"] = second
    rng = np.random.default_rng(332)
    runs = []
    sims = []
    for trial in range(5):
        ids = rng.choice(x.shape[0], int(0.8 * x.shape[0]), replace=False)
        other = fit_nmf(x[ids], k, seed=trial + 1)
        assert other.n_iter_ < 1000
        sim = cosine_similarity(nmf.components_, other.components_)
        i, j = linear_sum_assignment(-sim)
        sims.append(sim[i, j])
        alt = assignments(other, x)[0]
        runs.append(
            dict(
                repetition=trial + 1,
                mean_cosine=sim[i, j].mean(),
                ari=adjusted_rand_score(topic[a], alt),
            )
        )
    pd.DataFrame(runs).to_csv(DEST / "topic_stability.csv", index=False, float_format="%.8f")
    fine = []
    for floor in (0.10, 0.20, 0.30):
        group = assignments(nmf, allx, floor)[0]
        for s, subset in [("later", a), ("current", ~a)]:
            fine.append(dict(cut=floor, period=s, n=sum(subset), mixed=int(sum(group[subset] < 0))))
    pd.DataFrame(fine).to_csv(DEST / "topic_thresholds.csv", index=False)
    summary = []
    for t in range(-1, k):
        keep = topic == t
        words = (
            " | ".join(terms[np.argsort(-nmf.components_[t])[:12]])
            if t >= 0
            else "Mixed or no matching terms"
        )
        subset = queue[keep]
        summary.append(
            dict(
                topic=t,
                terms=words,
                n_later=sum(keep & a),
                n_current=sum(keep & ~a),
                share_later=sum(keep & a) / a.sum(),
                share_current=sum(keep & ~a) / (~a).sum(),
                cosine=np.array(sims)[:, t].mean() if t >= 0 else np.nan,
                coherence=coh[t] if t >= 0 else np.nan,
                teacher_positive=subset.label.mean(),
                recommend=subset.recommended.mean(),
                hours=subset.minutes.median() / 60,
            )
        )
    table = pd.DataFrame(summary)
    table.to_csv(DEST / "topics.csv", index=False, float_format="%.8f")
    queue[["period", "topic", "share", "alternate", "label", "confidence", chosen]].to_csv(
        DEST / "topic_assignments.csv", float_format="%.8f"
    )
    queue = queue.assign(month=queue.posted.str[:7])
    queue.groupby(["month", "topic"]).size().rename("flags").reset_index().to_csv(
        DEST / "topic_months.csv", index=False
    )
    print("Selected model", chosen, "k", k, "before", sum(a), "after", sum(~a))
    print(
        table[["topic", "n_later", "n_current", "cosine", "terms"]]
        .round(3)
        .to_string(index=False, max_colwidth=62)
    )
    print(pd.DataFrame(runs).mean())


if __name__ == "__main__":
    run()
