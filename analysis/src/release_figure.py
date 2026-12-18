"""Display queue composition, player experience and component stability with the same topic rows."""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

R = Path(__file__).resolve().parents[1]
D = R / "outputs/08_stratified"


def plot():
    (R / "figures").mkdir(exist_ok=True)
    stats = pd.read_csv(D / "topics.csv", index_col="topic")
    labels = pd.read_csv(D / "topic_names.csv", index_col="topic")
    counts = pd.read_csv(D / "deployment/topic_counts.csv", index_col="topic")
    frac = pd.read_csv(D / "deployment/topic_shares.csv", index_col="topic")
    assert set(stats.index) == set(labels.index) == set(frac.index) == set(counts.index)
    assert (counts.sum(axis=1) == stats.n_later + stats.n_current).all()
    assert np.allclose(frac, counts / counts.sum())
    order = stats.loc[stats.index >= 0].n_later.sort_values(ascending=False).index.tolist() + [-1]
    n = len(order)
    plt.rcParams.update(
        {
            "font.family": ["Times New Roman", "STIXGeneral"],
            "font.size": 9.1,
            "pdf.fonttype": 42,
            "text.color": "#151515",
        }
    )
    fig = plt.figure(figsize=(6.88, 1.00 + 0.218 * n))
    ax = fig.add_axes((0.008, 0, 0.985, 1))
    ax.set_xlim(0, 100)
    ax.set_ylim(n + 2.08, -2.65)
    ax.axis("off")

    def label(x, y, s, **kwargs):
        opts = dict(va="center", ha="center")
        opts.update(kwargs)
        return ax.text(x, y, s, **opts)

    label(0.3, -1.92, "Topic", ha="left", fontweight="bold", fontsize=10)
    label(47.2, -1.92, "Share of flagged reviews (%)", fontweight="bold", fontsize=10)
    label(72, -1.92, "Playtime", fontweight="bold", fontsize=10)
    label(89.9, -1.92, "Stability", fontweight="bold", fontsize=10)
    label(0.3, -0.98, "By maintenance-period count", ha="left", fontsize=8.2, color="#474747")
    label(72, -0.98, "Median h", fontsize=8.6)
    label(89.9, -0.98, "Matched cosine", fontsize=8.6)
    centers = [33.75, 42.75, 51.75, 60.75]
    for x, t in zip(centers, ["Jan ’25", "May ’25", "Apr ’26", "Jun ’26"]):
        label(x, -0.98, t, fontsize=8.7)
    ax.hlines([-0.49, n - 0.48], 0, 100, lw=0.75, color="#111111")
    peak = frac.max().max()
    for j, k in enumerate(order):
        if j:
            ax.hlines(j - 0.5, 0, 100, lw=0.4, color="#DCDCDC", zorder=-1)
        label(0.3, j, labels.loc[k, "name"], ha="left", fontsize=9.2)
        for x, t in zip(centers, frac.loc[k]):
            w = np.clip(t / peak, 0, 1)
            rgb = np.ones(3) - (np.ones(3) - np.array([0.69, 0.79, 0.90])) * w
            ax.add_patch(
                Rectangle((x - 4.38, j - 0.45), 8.76, 0.90, facecolor=rgb, edgecolor="none")
            )
            label(x, j, f"{100*t:.1f}")
        h = stats.loc[k, "hours"]
        label(72, j, f"{h:.0f}" if np.isfinite(h) else "–")
        if k == -1:
            label(89.9, j, "–")
        else:
            c = stats.loc[k, "cosine"]
            ax.plot([80.4, 92], [j, j], color="#c9c9c9", lw=0.75)
            ax.plot(80.4 + 11.6 * c, j, "o", mec="#244F81", mfc="#244F81", ms=3.6)
            label(99.7, j, f"{c:.2f}", ha="right", fontsize=9.0)
    label(0.3, n + 0.22, "Flagged reviews", ha="left", fontweight="bold")
    for x, t in zip(centers, counts.sum()):
        label(x, n + 0.22, f"{t:,}", fontweight="bold")
    label(80.4, n + 0.22, "0", fontsize=8.4)
    label(92, n + 0.22, "1", fontsize=8.4)
    ax.hlines(n + 0.83, 0, 100, lw=0.65, color="#111111")
    fig.canvas.draw()
    ren = fig.canvas.get_renderer()
    for elem in ax.texts:
        rect = elem.get_window_extent(ren)
        assert rect.x0 >= 0 and rect.x1 <= fig.bbox.width + 1, elem.get_text()
        if elem.get_position()[0] == 0.3:
            assert rect.x1 < ax.transData.transform((29.0, 0))[0], elem.get_text()
    for ext in ("pdf", "png"):
        fig.savefig(
            R / "figures" / ("release-queues." + ext),
            dpi=350,
            bbox_inches="tight",
            pad_inches=0.025,
        )
    plt.close(fig)


if __name__ == "__main__":
    plot()
