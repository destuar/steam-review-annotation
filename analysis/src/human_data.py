"""Load the reconciled human reference. Fold assignment never uses model outputs."""

import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANNOTATION = ROOT.parent
OUT = ROOT / "outputs" / "07_methods"
STUDIES = (
    "d0e61dd4-84b7-4931-85c4-86438fc86587",
    "0a9b17e7-b5f2-46c0-9b39-98190756e622",
    "19a1328f-9981-5a90-b0e3-32d19e2a7e1a",
)
SOURCES = ("development", "validation", "test")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def human_rows(ann=ANNOTATION):
    texts = {
        r["review_id"]: r["review_text"]
        for r in read_csv(ann / "runs/corpus-m2-v8/test-reviews.csv")
    }
    rows = []
    for source in SOURCES:
        path = "corpus-m2-v8/test/gold.csv" if source == "test" else f"m2/{source}.csv"
        for r in read_csv(ann / "results" / path):
            uid = r.get("id") or r["review_id"]
            rows.append(
                dict(
                    review_id=uid,
                    original=source,
                    useful=int(r["final_code"]),
                    text=texts[uid] if source == "test" else r["review_text"],
                    majority=int(r["original_majority"]),
                )
            )
    assert len(rows) == len({r["review_id"] for r in rows}) == 300
    assert len({" ".join(r["text"].casefold().split()) for r in rows}) == 300
    return sorted(rows, key=lambda r: r["review_id"])


def allocate(rows, seed=332):
    # Each cell is the allocation to A/B/C. Keep source balance as well as label balance.
    quotas = {
        "development": {1: (9, 8, 8), 0: (25, 25, 25)},
        "validation": {1: (10, 10, 9), 0: (23, 24, 24)},
        "test": {1: (12, 13, 13), 0: (21, 20, 21)},
    }
    result = {}
    for source, cells in quotas.items():
        for label, sizes in cells.items():
            ids = [r["review_id"] for r in rows if r["original"] == source and r["useful"] == label]
            ids.sort(key=lambda uid: hashlib.sha256(f"{seed}|{uid}".encode()).digest())
            assert len(ids) == sum(sizes)
            result.update(zip(ids, "".join(c * n for c, n in zip("ABC", sizes)), strict=True))
    assert len(result) == len(rows)
    return [result[r["review_id"]] for r in rows]
