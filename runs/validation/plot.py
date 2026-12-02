"""Draw useful-class F1 from the archived development and validation scores."""
import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--development-only", action="store_true")
args = parser.parse_args()
with (HERE.parent / "prompt-history.csv").open(newline="") as handle:
    development = {row["version"]: float(row["useful_f1"]) for row in csv.DictReader(handle)}
versions = list(development) if args.development_only else [f"v{i}" for i in range(1, 16)]
x = list(range(1, len(versions)+1))
width = max(7.2, len(versions) * .53)
fig, ax = plt.subplots(figsize=(width, 4.4), layout="constrained")
ax.plot(x, [development[v] for v in versions], "o--", color="#535962", label="Development · 100 reviews")
if args.development_only:
    for i, v in zip(x, versions):
        ax.annotate(f"{development[v]:.3f}", (i, development[v]), xytext=(0, 9),
                    textcoords="offset points", ha="center", fontsize=9)
    filename = HERE.parent / "development-useful-f1.png"
    ax.set_title("Useful-review F1 during prompt development", loc="left", fontweight="bold")
else:
    source = HERE / "scores.csv"
    if not source.exists():
        parser.exit(1, "Validation F1 is pending. Score the 15 locked prediction files against majority gold first.\n")
    with source.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    if [r["version"] for r in rows] != versions:
        parser.exit(1, "Expected scores for the 15 frozen versions.\n")
    if any(float(r["development_useful_f1"]) != development[r["version"]] for r in rows):
        parser.exit(1, "The development history differs from the scored comparison.\n")
    scores = [float(r["useful_f1"]) if r["useful_f1"] else float("nan") for r in rows]
    ax.plot(x, scores, "s-", color="#175578", label="Validation · 100 reviews (95% CI)")
    for i, row in zip(x, rows):
        if row["lower_95"] and row["upper_95"]:
            low, high = float(row["lower_95"]), float(row["upper_95"])
            ax.vlines(i, low, high, color="#175578", linewidth=1.5)
            ax.hlines([low, high], i-.06, i+.06, color="#175578", linewidth=1.5)
    ax.set_title("Useful-review F1 on development and validation reviews", loc="left", fontweight="bold")
    filename = HERE / "useful-f1.png"
ax.set(xticks=x, xticklabels=[v.upper() for v in versions], ylim=(0, 1.02),
       xlim=(.65,len(versions)+.35), xlabel="Frozen prompt version", ylabel="Useful-class F1")
ax.set_axisbelow(True)
ax.grid(axis="y", color="#dfe2e5", linewidth=.7)
ax.spines[["right","top"]].set_visible(False)
ax.legend(loc="lower right", frameon=False)
fig.savefig(filename, dpi=220, facecolor="white")
print(filename)
