"""Verify strict acceptance and plot both the proposed and retained prompt performance."""

import math
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from human_data import ROOT, OUT
from stratified_evaluate import measure

D = ROOT / "outputs/11_extension"
S = ROOT / "outputs/08_stratified"
P = ROOT / "figures"


def score(name, role):
    ref = pd.read_csv(S / "reference.csv").set_index("review_id")
    df = pd.read_csv(D / name / (role + ".csv")).set_index("id").sort_index()
    r = {"test": "evaluation"}.get(role, role)
    assert len(df) == 100 and df.index.equals(ref.index[ref.role == r]) and df.index.is_unique
    assert df.gold.equals(ref.loc[df.index, "useful"])
    assert df.confidence.between(0, 20).all()
    return measure(df.gold.to_numpy(), df.prediction.to_numpy())


def audit():
    curve = pd.read_csv(D / "trajectory.csv")
    proposed = pd.read_csv(D / "candidates.csv")
    winner = json.loads((D / "selection.json").read_text())
    assert len(proposed) == 2 * (len(curve) - 1)
    assert (curve.development.diff().dropna() >= 0).all()
    parent = "r0"
    for pt in curve.itertuples(index=False):
        if pt.round:
            pool = proposed[proposed["round"] == pt.round]
            assert set(pool.parent) == {parent} and len(pool) == 2
            for it in pool.itertuples():
                m = score(it.name, "development")
                assert all(m[k] == getattr(it, k) for k in ["tp", "fp", "fn"])
                assert np.isclose(m["f1"], it.f1, atol=1e-12)
                assert (D / it.name / "validation.csv").exists() == bool(it.accepted)
            best = pool.sort_values(["f1", "words", "name"], ascending=[False, True, True]).iloc[0]
            if best.f1 > score(parent, "development")["f1"] + 1e-12:
                assert pt.accepted and pt.incumbent == best["name"]
                parent = pt.incumbent
            else:
                assert not pt.accepted and pt.incumbent == parent
        for role in ("development", "validation"):
            assert np.isclose(score(parent, role)["f1"], getattr(pt, role), atol=1e-12)
    best = curve.loc[curve.validation.idxmax()]
    assert winner["selected"] == best.incumbent
    assert list(D.glob("*/test.csv")) == [D / winner["selected"] / "test.csv"]
    test = pd.read_csv(D / winner["selected"] / "test.csv").set_index("id")
    scores = test[test.prediction == 1]
    cutoffs = []
    for label, n in [
        ("top_fifth_of_posts", math.ceil(0.2 * len(test))),
        ("top_fifth_of_flags", math.ceil(0.2 * len(scores))),
    ]:
        cut = scores.confidence.nlargest(n).min()
        high = scores[scores.confidence > cut]
        at = scores[scores.confidence == cut]
        take = n - len(high)
        exp = high.gold.sum() + take * at.gold.mean()
        cutoffs.append(
            dict(
                policy=label,
                n=n,
                confidence=cut,
                tied=len(at),
                positives_tied=at.gold.sum(),
                expected_hits=exp,
                minimum_hits=high.gold.sum() + max(0, take - (len(at) - at.gold.sum())),
                maximum_hits=high.gold.sum() + min(take, at.gold.sum()),
                expected_recall=exp / test.gold.sum(),
            )
        )
    pd.DataFrame(cutoffs).to_csv(S / "tied_choices.csv", index=False, float_format="%.6f")
    print(pd.DataFrame(cutoffs).to_string(index=False))
    report = score(winner["selected"], "test")
    print(
        "Verified all proposals, retained responses, validation selection and test metrics",
        winner["selected"],
        report,
    )
    print(curve.round(4).to_string(index=False))
    return curve, proposed, best


def plot(curve, proposed, best):
    plt.rcParams.update(
        {
            "font.family": ["Times New Roman", "STIXGeneral"],
            "pdf.fonttype": 42,
            "font.size": 9.5,
            "text.color": "#151515",
            "axes.labelcolor": "#171717",
            "xtick.color": "#222222",
            "ytick.color": "#222222",
        }
    )
    fig, ax = plt.subplots(figsize=(6.90, 2.66))
    ax.set_xlim(-0.22, len(curve) - 0.78)
    hi = max(curve.development.max(), curve.validation.max())
    low = min(proposed.f1.min(), curve.development.min(), curve.validation.min())
    bottom = np.floor((low - 0.006) / 0.025) * 0.025
    top = np.ceil((hi + 0.003) / 0.025) * 0.025
    step = 0.025 if top - bottom <= 0.16 else 0.05
    yt = np.arange(bottom, top + 0.002, step)
    ax.set_ylim(bottom - 0.003, top + 0.005)
    ax.set_xticks(curve["round"], ["0\nCodebook"] + [str(n) for n in curve["round"][1:]])
    ax.set_yticks(yt, [("%.3f" % t).lstrip("0") for t in yt])
    ax.grid(axis="y", lw=0.45, color="#D3D3D3")
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=4)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.axvline(best["round"], color="#999999", lw=0.78, linestyle=(0, (2, 2)))
    ax.plot(
        curve["round"],
        curve.development,
        lw=1.6,
        color="#244F81",
        marker="o",
        markersize=5.2,
        mec="white",
        mew=0.7,
        label="Retained development F1",
        zorder=4,
    )
    ax.plot(
        curve["round"],
        curve.validation,
        lw=1.28,
        linestyle=(0, (4, 1.8)),
        color="#A54827",
        marker="s",
        markersize=4.6,
        mec="#A54827",
        mfc="white",
        mew=1,
        label="Validation F1",
        zorder=3,
    )
    # Horizontal separation for crosses that would obscure other markers.
    declined = proposed[~proposed.accepted].copy()
    close = declined.apply(
        lambda r: min(abs(curve.loc[r["round"], k] - r.f1) for k in ("development", "validation"))
        < 0.010,
        axis=1,
    )
    dup = declined.duplicated(["round", "f1"], keep=False)
    declined["x"] = (
        declined["round"]
        + np.where(dup, np.where(declined.name.str.endswith("a"), -0.039, 0.039), 0)
        + np.where(close, -0.148, 0)
    )
    ax.scatter(
        declined.x,
        declined.f1,
        marker="x",
        color="#5C5C5C",
        linewidths=1,
        s=24,
        label="Rejected development F1",
        zorder=5,
    )
    ax.set_xlabel("Revision round", labelpad=-7)
    ax.set_ylabel("Useful-class F1", labelpad=5)
    ax.legend(
        ncol=3,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.037),
        frameon=False,
        handlelength=1.85,
        handletextpad=0.47,
        fontsize=9.4,
        borderaxespad=0,
        columnspacing=1.6,
    )
    fig.subplots_adjust(left=0.094, bottom=0.23, top=0.825, right=0.988)
    P.mkdir(exist_ok=True)
    fig.savefig(P / "prompt-search.pdf", metadata={"CreationDate": None})
    fig.savefig(P / "prompt-search.png", dpi=340)
    plt.close(fig)


if __name__ == "__main__":
    plot(*audit())
