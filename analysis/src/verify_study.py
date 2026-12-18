"""Verify saved study outputs against each other and the original annotation records."""

from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import argparse
import re
from human_data import ANNOTATION, human_rows, allocate
from math import isclose

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
H = OUT / "08_stratified"
P = OUT / "11_extension"
C = OUT / "10_corpus"


def content(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf8") as stream:
        yield from csv.DictReader(stream)


def lookup(path, key="review_id"):
    result = {}
    for r in read(path):
        assert r[key] not in result
        result[r[key]] = r
    return result


def plus(value):
    return value in ("1", "True")


def counts(truth, guesses):
    assert truth.keys() == guesses.keys()
    matrix = Counter((int(y), int(guesses[k])) for k, y in truth.items())
    tp, fp, fn, tn = [matrix[i, j] for i, j in [(1, 1), (0, 1), (1, 0), (0, 0)]]
    assert tp + fp + fn + tn == len(truth)
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, f1=2 * tp / (2 * tp + fp + fn))


def check(a, b):
    for k in ("tp", "fp", "fn", "tn", "f1"):
        if k in a and k in b:
            assert isclose(float(a[k]), float(b[k]), abs_tol=1e-7), (a, b)


def evidence():
    ref = lookup(H / "reference.csv")
    assert len(ref) == 300 and sum(int(r["useful"]) for r in ref.values()) == 92
    rows = human_rows()
    for row, fold in zip(rows, allocate(rows), strict=True):
        record = ref[row["review_id"]]
        assert record["fold"] == fold
        assert int(record["useful"]) == row["useful"]
        assert len(re.findall(r"\w+", row["text"])) == int(record["words"])
        assert len(row["text"]) == int(record["chars"])
    assert sum(int(r["useful"]) * int(r["recommended"]) for r in ref.values()) == 35
    splits = {g: {k: int(r["useful"]) for k, r in ref.items() if r["fold"] == g} for g in "ABC"}
    assert [(len(s), sum(s.values())) for s in splits.values()] == [(100, 31), (100, 31), (100, 30)]
    assert (
        sum(len(set(r["rater_" + str(j)] for j in range(1, 4))) == 1 for r in ref.values()) == 214
    )

    def score(folder, split):
        df = lookup(folder / (split + ".csv"), "id")
        y = splits[{"development": "A", "validation": "B", "test": "C"}[split]]
        assert y == {k: int(r["gold"]) for k, r in df.items()}
        assert all(0 <= int(r["confidence"]) <= 20 for r in df.values())
        return counts(y, {k: r["prediction"] for k, r in df.items()})

    initial = OUT / "09_search"
    assert content(P / "protocol.json")["prefix_sha256"] == sha(initial / "selection.json")
    for path in initial.glob("r*/*"):
        if path.suffix in {".csv", ".txt"}:
            assert sha(path) == sha(P / path.relative_to(initial)), path
    curve = list(read(P / "trajectory.csv"))
    proposals = list(read(P / "candidates.csv"))
    assert len(proposals) == 2 * (len(curve) - 1)
    parent = "r0"
    history = {}
    inactive = 0
    for number, row in enumerate(curve):
        assert int(row["round"]) == number
        if number:
            pool = [a for a in proposals if int(a["round"]) == number]
            assert len(pool) == 2 and all(a["parent"] == parent for a in pool)
            for a in pool:
                check(score(P / a["name"], "development"), a)
                assert (P / a["name"] / "validation.csv").exists() == plus(a["accepted"])
                assert (
                    (P / a["name"] / "prompt.txt")
                    .read_bytes()
                    .startswith((P / "r0/prompt.txt").read_bytes())
                )
            best = min(pool, key=lambda a: (-float(a["f1"]), int(a["words"]), a["name"]))
            improve = float(best["f1"]) > float(curve[number - 1]["development"])
            if improve:
                parent = best["name"]
            assert plus(row["accepted"]) == improve
            assert all(plus(a["accepted"]) == (a["name"] == parent) for a in pool)
            if number > 5:
                assert inactive < 2
                inactive = 0 if improve else inactive + 1
        assert parent == row["incumbent"]
        for role in ("development", "validation"):
            assert isclose(score(P / parent, role)["f1"], float(row[role]), abs_tol=1e-12)
        history[parent] = float(row["validation"])
    stop = content(P / "stopping.json")
    if stop["reason"] == "patience":
        assert inactive == 2
    winner = max(history, key=history.get)
    plan = content(P / "selection.json")
    assert winner == plan["selected"] and history == plan["validation"]
    assert sha(P / winner / "prompt.txt") == plan["prompt_sha256"]
    assert {p.parent.name for p in P.glob("*/test.csv")} == {winner}
    test = score(P / winner, "test")
    check(test, content(P / "evaluation.json"))
    screen = lookup(H / "screen.csv", "model")
    check(screen["selected"], test)
    check(screen["codebook"], score(OUT / "07_methods/prompt/v01", "test"))
    assert sum(int(r["words"]) for r in ref.values() if r["fold"] == "C") == 9218
    for regime in ["human", "weak"]:
        path = H / (regime + "_scores.csv")
        if not path.exists():
            continue
        scores = lookup(path)
        assert splits["C"] == {k: int(r["useful"]) for k, r in scores.items()}
        for row in read(H / "metrics.csv"):
            if row["training"] != regime:
                continue
            model = row["model"]
            threshold = 0 if "_svm" in model else 0.5
            check(
                row,
                counts(splits["C"], {k: float(r[model]) >= threshold for k, r in scores.items()}),
            )
    short = {k for k, r in ref.items() if int(r["words"]) <= 2}
    assert len(short) == 16 and not any(int(ref[k]["useful"]) for k in short)
    assert len(short & set(splits["C"])) == 3
    samples = lookup(H / "short/human_refit.csv")
    keep = {k: v for k, v in splits["C"].items() if k not in short}
    for row in read(H / "short/human_policy.csv"):
        if row["policy"] == "drop_both":
            check(row, counts(keep, {k: float(samples[k][row["model"]]) >= 0.5 for k in keep}))
    for path in [
        H / "stability_predictions.csv",
        H / "balanced_stability_predictions.csv",
        H / "short/long_predictions.csv",
    ]:
        seen = defaultdict(set)
        for r in read(path):
            key = r["review_id"]
            assert key not in seen[r["seed"]] and ref[key]["useful"] == r["useful"]
            seen[r["seed"]].add(key)
        ids = set(ref) - short if path.name == "long_predictions.csv" else set(ref)
        assert len(seen) == 20 and all(v == ids for v in seen.values())
    print(
        "Verified 300 coded reviews, all",
        len(proposals),
        "proposals, selection",
        winner,
        "and test",
        test,
    )
    print("Verified matched human results, two-word ablations and all repeated fold IDs.")
    return ref, plan


def verify_production(ref, plan):
    summary = content(C / "summary.json")
    assert summary["labels_sha256"] == sha(C / "labels.csv")
    cfg = content(C / "config.json")
    assert cfg["cap_usd"] == summary["cap_usd"] == 197.80 and summary["upper_usd"] <= cfg["cap_usd"]
    assert cfg["folds_sha256"] == sha(H / "reference.csv")
    assert summary["config_sha256"] == sha(C / "config.json")
    assert cfg["prompt_sha256"] == plan["prompt_sha256"]
    assert sha(ROOT / cfg["prompt_path"]) == plan["prompt_sha256"]
    incoming = lookup(C / "labels.csv")
    assert len(incoming) == 118563 and not incoming.keys() & ref.keys()
    assert len(incoming) == summary["valid"] == summary["distinct_responses"] == cfg["target"]
    remaining = set(incoming) | set(ref)
    digest = hashlib.sha256()
    with gzip.open(ANNOTATION / "data/starfield.clean.jsonl.gz", "rb") as stream:
        for line in stream:
            digest.update(line)
            review = json.loads(line)
            key = review["id"]
            remaining.remove(key)
            if key in ref:
                assert int(review["recommended"]) == int(ref[key]["recommended"])
    assert not remaining and digest.hexdigest() == cfg["frame_sha256"]

    assert all(
        int(r["label"]) in (0, 1) and 0 <= int(r["confidence"]) <= 20 for r in incoming.values()
    )
    assert sum(int(r["label"]) for r in incoming.values()) == summary["useful"]
    group = lookup(H / "period_roles.csv.gz")
    assert len(group) == 117603 and group.keys() <= incoming.keys()
    assert len(incoming) - len(group) == 960
    for seed in range(3):
        s = "s" + str(seed)
        mapping = {}
        for k, r in group.items():
            if r[s] in ("train", "validation", "test"):
                assert mapping.setdefault(r["group"], r[s]) == r[s]
        chosen = next(
            r
            for r in read(H / "period_selected.csv")
            if int(r["seed"]) == seed and r["period"] == "validation"
        )
        scores = list(read(H / f"period_metrics_{seed}.csv"))
        val = [r for r in scores if r["period"] == "validation"]
        assert (
            len(val) == 19
            and max(val, key=lambda r: (float(r["f1"]), float(r["ap"])))["model"] == chosen["model"]
        )
        pred = lookup(H / f"period_scores_{seed}.csv.gz")
        assert pred.keys() == {k for k, r in group.items() if r[s] != "train"}
        assert all(
            r["period"] == group[k][s] and r["label"] == incoming[k]["label"]
            for k, r in pred.items()
        )
        for role in ("test", "later", "current", "validation"):
            cases = {k: int(t["label"]) for k, t in pred.items() if t["period"] == role}
            for r in scores:
                if r["period"] != role:
                    continue
                m = r["model"]
                check(
                    counts(
                        cases, {k: float(pred[k][m]) >= (0 if "_svm" in m else 0.5) for k in cases}
                    ),
                    r,
                )
        if not seed:
            m = chosen["model"]
            queue = {
                k
                for k, r in pred.items()
                if r["period"] in ("later", "current")
                and float(r[m]) >= (0 if "_svm" in m else 0.5)
            }
            assert lookup(H / "topic_assignments.csv").keys() == queue
    sizes = list(read(H / "short/corpus_split_sizes.csv"))
    assert len(sizes) == 45
    for seed in range(3):
        for role in ("train", "validation", "test", "later", "current"):
            sub = [r for r in sizes if int(r["seed"]) == seed and r["role"] == role]
            assert len(sub) == 3 and len({int(r["n"]) - int(r["short"]) for r in sub}) == 1
    long_results = list(read(H / "short/corpus_policy.csv"))
    for seed in range(3):
        common = None
        for condition in ("individual", "group", "drop"):
            raw = lookup(H / f"short/short_{condition}_{seed}.csv.gz")
            ids = {
                k: int(v["label"])
                for k, v in raw.items()
                if v["period"] == "test" and int(v["words"]) > 2
            }
            if common is None:
                common = ids
            assert common == ids
            assert all(incoming[k]["label"] == v["label"] for k, v in raw.items())
            for line in long_results:
                if (
                    line["period"] != "test"
                    or line["group"] != "long"
                    or line["policy"] != condition
                    or int(line["seed"]) != seed
                ):
                    continue
                check(counts(ids, {k: float(raw[k][line["model"]]) >= 0.5 for k in ids}), line)
    topics = lookup(H / "topic_assignments.csv")
    bins = Counter(int(t["topic"]) for t in topics.values())
    windows = list(read(H / "deployment/topic_counts.csv"))
    assert all(
        bins[int(t["topic"])] == sum(int(v) for k, v in t.items() if k != "topic") for t in windows
    )
    assert sum(bins.values()) == 3737 and bins[-1] == 10
    assert all((float(t["share"]) >= 0.2) == (int(t["topic"]) >= 0) for t in topics.values())
    selected_human = next(read(H / "deployment/primary_human.csv"))
    pred_human = lookup(H / "deployment/primary_human_scores.csv")
    winner = next(
        r
        for r in read(H / "period_selected.csv")
        if r["seed"] == "0" and r["period"] == "validation"
    )
    assert selected_human["model"] == winner["model"]
    assert float(selected_human["max_abs_diff"]) < 1e-5
    assert int(selected_human["checked_predictions"]) == len(group) - int(selected_human["train_n"])
    check(
        selected_human,
        counts(
            {k: int(r["useful"]) for k, r in ref.items() if r["fold"] == "C"},
            {k: int(r["prediction"]) for k, r in pred_human.items()},
        ),
    )
    assert set(pred_human) == {k for k, r in ref.items() if r["fold"] == "C"}
    top = sorted(pred_human.values(), key=lambda row: (-float(row["score"]), row["review_id"]))[:20]
    assert sum(int(r["words"]) for r in top) == 6043
    assert all(int(r["useful"]) == 1 for r in top)
    scores = lookup(H / "deployment/confidence_scores.csv")
    filt = list(read(H / "deployment/confidence_training.csv"))
    truth = {k: int(r["useful"]) for k, r in ref.items() if r["fold"] == "C"}
    assert len(filt) == 7 and set(truth) == set(scores)
    assert len({(r["n"], r["pos"]) for r in filt[1:]}) == 1
    totals = Counter()
    pos = Counter()
    ids = set()
    for entry in read(H / "deployment/confidence_membership.csv.gz"):
        k = entry["review_id"]
        assert k in group and k not in ids and int(entry["all"]) == 1
        ids.add(k)
        assert int(entry["max_only"]) == int(incoming[k]["confidence"] == "20")
        for f in filt:
            m = f["condition"]
            if int(entry[m]):
                totals[m] += 1
                pos[m] += int(incoming[k]["label"])
    assert ids == set(group)
    for f in filt:
        m = f["condition"]
        assert int(f["n"]) == totals[m] and int(f["pos"]) == pos[m]
        check(f, counts(truth, {k: float(v[m]) >= 0.5 for k, v in scores.items()}))
    print(
        "Verified full-corpus exclusions, labels, period-specific scores, topic membership, short-review splits and confidence controls."
    )


def verify_checksums():
    entries = (ROOT / "SHA256SUMS").read_text().splitlines()
    for line in entries:
        digest, name = line.split("  ", 1)
        path = (ROOT / name).resolve()
        assert path.is_relative_to(OUT) and sha(path) == digest, name
    print("Verified", len(entries), "archived output hashes.")


if __name__ == "__main__":
    assert __debug__, "Enable Python assertions to verify the results."
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--human-only", action="store_true", help="Skip the full-corpus checks")
    parser.add_argument(
        "--checksums", action="store_true", help="Check exact bytes of all saved outputs"
    )
    args = parser.parse_args()
    if args.checksums:
        verify_checksums()
    ref, plan = evidence()
    if not args.human_only:
        verify_production(ref, plan)
