"""Draw useful-class F1 from the archived development and validation scores."""
import argparse
import csv
from math import isfinite, nan
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import FormatStrFormatter

HERE = Path(__file__).resolve().parent


def development_chart(development):
    versions = list(development)
    x = list(range(1, len(versions) + 1))
    fig, ax = plt.subplots(figsize=(max(7.2, len(versions) * .53), 4.4), layout="constrained")
    ax.plot(x, [development[v] for v in versions], "o--", color="#535962", label="Development · 100 reviews")
    for i, v in zip(x, versions):
        ax.annotate(f"{development[v]:.3f}", (i, development[v]), xytext=(0, 9),
                    textcoords="offset points", ha="center", fontsize=9)
    ax.set_title("Useful-review F1 during prompt development", loc="left", fontweight="bold")
    ax.set(xticks=x, xticklabels=[v.upper() for v in versions], ylim=(0, 1.02),
           xlim=(.65, len(versions) + .35), xlabel="Frozen prompt version", ylabel="Useful-class F1")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dfe2e5", linewidth=.7)
    ax.spines[["right", "top"]].set_visible(False)
    ax.legend(loc="lower right", frameon=False)
    return fig


def validation_chart(development, rows):
    versions = [r["version"] for r in rows]
    if versions != [f"v{i}" for i in range(1, 16)]:
        raise ValueError("Expected scores for the 15 frozen versions in order.")
    if any(float(r["development_useful_f1"]) != development[r["version"]] for r in rows):
        raise ValueError("The development history differs from the scored comparison.")

    x = list(range(1, len(versions) + 1))
    validation = [float(r["useful_f1"] or nan) for r in rows]
    lower = [float(r["lower_95"] or nan) for r in rows]
    upper = [float(r["upper_95"] or nan) for r in rows]
    accent, dev_color, shade = "#075B55", "#545D69", "#E2F1EE"
    ink, muted = "#18252A", "#48555C"
    fig, ax = plt.subplots(figsize=(10, 5.6))
    fig.subplots_adjust(left=.085, right=.835, bottom=.195, top=.78)
    fig.text(.083, .917, "Identifying useful feedback in Steam reviews", fontsize=22,
             fontweight="bold", color=ink)
    fig.text(.085, .862, "Starfield   ·   100 development reviews and 100 held-out reviews",
             fontsize=11, color=muted)
    ax.set_axisbelow(True)
    ax.fill_between(x, lower, upper, color=shade, linewidth=0, zorder=0)
    ax.grid(axis="y", color="#C9D1D4", linewidth=.55, alpha=.8)
    ax.plot(x, [development[v] for v in versions], color=dev_color, linewidth=1.65,
            linestyle=(0, (3, 2.8)), marker="o", markersize=4.4, markerfacecolor="white",
            markeredgewidth=1.15, zorder=3)
    ax.plot(x, validation, color=accent, linewidth=2.4, marker="o", markersize=4.8, zorder=4)

    for label, value, color in (("Development", development[versions[-1]], dev_color),
                                ("Validation", validation[-1], accent)):
        if isfinite(value):
            ax.annotate(f"{label}\n{value:.3f}", (x[-1], value), xytext=(10, 0),
                        textcoords="offset points", va="center", linespacing=1.3,
                        fontsize=10.5, color=color, fontweight="semibold")

    observed = [i for i, value in enumerate(validation) if isfinite(value)]
    if observed:
        peak = max(observed, key=validation.__getitem__)
        ax.scatter(x[peak], validation[peak], s=65, facecolor="white", edgecolor=accent,
                   linewidth=1.8, zorder=5)
        ax.annotate(f"Validation peak\n{versions[peak].upper()}  ·  {validation[peak]:.3f}",
                    (x[peak], validation[peak]), xytext=(0, -62), textcoords="offset points",
                    ha="center", va="top", fontsize=9.2, linespacing=1.35, color=accent,
                    arrowprops=dict(arrowstyle="-", color=accent, linewidth=.75, shrinkB=5))

    # Zoom the F1 axis to the observed range, including every confidence limit.
    finite = [v for v in [*development.values(), *lower, *upper, *validation] if isfinite(v)]
    floor = int(min(finite) * 10)
    ax.set(xticks=x, xticklabels=[v.upper() for v in versions], xlim=(.82, x[-1]+.12),
           yticks=[i / 10 for i in range(floor, 11)], ylim=(floor / 10 - .01, 1.01))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.1f"))
    ax.set_xlabel("Prompt version", fontsize=10, color=muted, labelpad=10)
    ax.set_ylabel("Useful-class F1", fontsize=10, color=muted, labelpad=9)
    ax.tick_params(which="both", length=0, labelsize=9, colors=muted, pad=6)
    ax.spines[:].set_visible(False)

    fig.add_artist(Rectangle((.085, .043), .021, .018, transform=fig.transFigure,
                             facecolor=shade, edgecolor="#96BDB7", linewidth=.65))
    fig.text(.115, .052, "Shading shows the 95% confidence interval for each validation score.",
             va="center", fontsize=9.3, color=muted)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development-only", action="store_true")
    args = parser.parse_args()
    with (HERE.parent / "prompt-history.csv").open(newline="") as handle:
        development = {r["version"]: float(r["useful_f1"]) for r in csv.DictReader(handle)}
    if args.development_only:
        fig = development_chart(development)
        filename = HERE.parent / "development-useful-f1.png"
    else:
        source = HERE / "scores.csv"
        if not source.exists():
            parser.exit(1, "Score the 15 locked validation prediction files before plotting.\n")
        with source.open(newline="") as handle:
            fig = validation_chart(development, list(csv.DictReader(handle)))
        filename = HERE / "useful-f1.png"
        with matplotlib.rc_context({"svg.hashsalt": "steam-review-validation"}):
            fig.savefig(filename.with_suffix(".svg"), metadata={"Date": None}, facecolor="white")
    fig.savefig(filename, dpi=220, facecolor="white")
    plt.close(fig)
    print(filename)


if __name__ == "__main__":
    main()
