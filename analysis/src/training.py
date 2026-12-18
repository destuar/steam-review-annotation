"""Shared feature definitions and reporting strata for the consolidated study."""

import re
from functools import lru_cache

import numpy as np
import pandas as pd
import simplemma

from human_data import ROOT

# Keep contractions in lexical features. The pretrained GloVe vocabulary uses word tokens.
GLOVE_TOKEN_PATTERN = r"(?u)\b\w+\b"
R1_PARAMS = {
    "token_pattern": r"(?u)\b\w[\w']*\b",
    "lowercase": True,
    "stop_words": None,
    "sublinear_tf": True,
    "ngram_range": (1, 2),
    "max_features": 200_000,
    "min_df": 5,
    "max_df": 0.9,
    "dtype": np.float32,
}


@lru_cache(maxsize=150_000)
def lemma(word):
    if not word.isalpha() or word in {"no", "not", "never", "nor"}:
        return word
    base = simplemma.lemmatize(word, lang="en").lower()
    return base if base.isalpha() else word


def normalize(text):
    words = re.findall(R1_PARAMS["token_pattern"], text.lower())
    return " ".join(map(lemma, words))


def playtime_bucket(minutes):
    """Report hours played at posting in left-closed intervals."""
    return pd.cut(
        np.asarray(minutes, dtype=float),
        bins=[-np.inf, 120, 1440, 4500, 8940, np.inf],
        labels=["<2h", "2-24h", "24-75h", "75-149h", ">=149h"],
        right=False,
    )


def patch_window(created, major_only=False):
    """Assign each post to the latest update available at its posting date in UTC."""
    releases = pd.read_csv(ROOT / "outputs/00_patches/patches.csv", dtype={"label": str})
    if major_only:
        releases = releases.loc[releases.is_major]
    releases = releases.sort_values("release_date")
    boundaries = pd.DatetimeIndex(pd.to_datetime(releases.release_date, utc=True))
    postings = pd.DatetimeIndex(pd.to_datetime(created, utc=True))
    names = ["before " + releases.label.iloc[0], *releases.label]
    return np.take(np.asarray(names, dtype=object), boundaries.searchsorted(postings, side="right"))
