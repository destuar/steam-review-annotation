"""Matched reading budgets on the primary 100 test cases."""

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
import numpy as np
import pandas as pd
from human_data import ROOT
from stratified_evaluate import D


def plot():
    p = ROOT / "figures"
    p.mkdir(exist_ok=True)
    table = pd.read_csv(D / "queues.csv").set_index(["order", "pct"])
    labels = {
        "human_prefix": "BGE score",
        "human_ratio": "BGE score per word",
        "longest": "Longest first",
        "shortest": "Shortest first",
        "random": "Random",
    }
    colors = ["#244F81", "#A54827", "#575757", "#7D6791", "#777777"]
    dashes = ["-", (0, (4.5, 1.6)), (0, (5.6, 1.6, 1.2, 1.5)), (0, (2, 1)), (0, (0.75, 1.35))]
    plt.rcParams.update(
        {
            "font.family": ["Times New Roman", "STIXGeneral"],
            "pdf.fonttype": 42,
            "font.size": 9.4,
            "text.color": "#151515",
            "axes.labelcolor": "#171717",
            "xtick.color": "#262626",
            "ytick.color": "#262626",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(6.9, 2.94), sharey=True)
    for ax, x, lab, title in zip(
        axes,
        ["count_hits", "budget_hits"],
        ["Reviews opened", "Available words (%)"],
        ["A    Limit by review count", "B    Limit by word count"],
    ):
        ax.set_title(title, loc="left", fontsize=10.3, fontweight="bold", pad=7)
        ax.set_xlim(0, 100)
        ax.set_ylim(0, 30.5)
        ax.set_xticks(range(0, 101, 20))
        ax.set_yticks(range(0, 31, 5))
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=4)
        ax.grid(axis="y", color="#D3D3D3", linewidth=0.46)
        for s in ax.spines.values():
            s.set_visible(False)
        for i, (m, name) in enumerate(labels.items()):
            a = table.loc[m, x].to_numpy()
            assert len(a) == 100 and np.isclose(a[-1], 30) and (np.diff(a) >= 0).all()
            ax.plot(
                np.arange(101),
                np.r_[0, a],
                color=colors[i],
                lw=1.46 if i < 2 else 1.07,
                drawstyle="default" if m == "random" else "steps-post",
                ls=dashes[i],
                label=name,
                clip_on=False,
                zorder=7 - i,
            )
        ax.set_xlabel(lab, labelpad=3)
    axes[0].set_ylabel("Useful reviews found", labelpad=5)
    fig.legend(
        *axes[0].get_legend_handles_labels(),
        loc="lower center",
        bbox_to_anchor=(0.516, 0.008),
        ncol=5,
        frameon=False,
        handlelength=2.05,
        handletextpad=0.48,
        columnspacing=1.15,
        fontsize=9.1,
    )
    fig.subplots_adjust(left=0.076, bottom=0.272, right=0.971, top=0.877, wspace=0.145)
    fig.savefig(p / "reading-budgets.pdf", metadata={"CreationDate": None})
    fig.savefig(p / "reading-budgets.png", dpi=340)
    plt.close(fig)


if __name__ == "__main__":
    plot()
