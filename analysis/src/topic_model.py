"""Topic settings and scoring used by the release-window analysis."""

from pathlib import Path

import numpy as np
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

K_GRID = (6, 8, 10, 12, 15)
TOPIC_TOKEN_PATTERN = r"(?u)\b(?!\d+\b)\w[\w']+\b"
_domain = Path(__file__).with_name("topic_stopwords.txt").read_text().splitlines()
STOPWORDS = sorted(ENGLISH_STOP_WORDS.union(_domain))


def fit_nmf(X, k, seed=0):
    estimator = NMF(init="nndsvda", n_components=k, max_iter=1000, random_state=seed)
    return estimator.fit(X)


def npmi_coherence(components, presence, n_words=10):
    """Average pairwise normalized PMI among each component's strongest terms.

    The diagonal of the joint frequency matrix gives marginal frequencies.
    A pair that never occurs together receives the limiting value of -1.
    """
    coherence = []
    for ranking in np.argsort(-components, axis=1)[:, :n_words]:
        selected = presence[:, ranking]
        joint = (selected.T @ selected).toarray() / presence.shape[0]
        i, j = np.triu_indices(len(ranking), k=1)
        probability = joint[i, j]
        seen = probability > 0
        independent = joint[i, i] * joint[j, j]
        scores = np.full(probability.shape, -1.0)
        observed = probability[seen]
        scores[seen] = np.log(observed / independent[seen]) / -np.log(observed)
        coherence.append(scores.mean())
    return np.asarray(coherence)


def assign(weights, threshold):
    """Return a primary topic, its share of fitted mass, and any close alternative."""
    ranked = np.argsort(-weights, axis=1)[:, :2]
    first, second = np.take_along_axis(weights, ranked, axis=1).T
    mass = weights.sum(axis=1)
    fraction = first / np.where(mass > 0, mass, 1.0)
    clear = (mass > 0) & (fraction >= threshold)
    primary = np.where(clear, ranked[:, 0], -1)
    alternate = np.where(clear & (second >= first * 0.75), ranked[:, 1], -1)
    return primary, fraction, alternate
