"""Post hoc analysis of the primary test group after excluding carried-forward unanimous decisions."""

from pathlib import Path
import csv
import json
from human_data import ANNOTATION, ROOT
from verify_study import lookup, counts, read

H = ROOT / "outputs/08_stratified"
P = ROOT / "outputs/11_extension"


def main():
    test = {k: v for k, v in lookup(H / "reference.csv").items() if v["fold"] == "C"}
    carried = {
        x["id"]
        for source in ("development", "validation")
        for x in read(ANNOTATION / f"results/m2/{source}.csv")
        if x["decision_source"] == "original_unanimous"
    }
    assert len(carried) == 138
    assert len(test.keys() & carried) == 50
    chosen = json.loads((P / "selection.json").read_text())["selected"]
    records = []
    names = [
        ("selected", P / chosen / "test.csv"),
        ("codebook", ROOT / "outputs/07_methods/prompt/v01/test.csv"),
    ]
    for condition, source in names:
        outcomes = lookup(source, "id")
        assert outcomes.keys() == test.keys()
        for group, mask in (("all", set(test)), ("omit_earlier_unanimous", test.keys() - carried)):
            gold = {k: int(test[k]["useful"]) for k in mask}
            pred = {k: int(outcomes[k]["prediction"]) for k in mask}
            stats = counts(gold, pred)
            records.append(
                dict(model=condition, group=group, n=len(gold), useful=sum(gold.values()), **stats)
            )
    with (H / "deployment/annotation_sensitivity.csv").open("w", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    print(records)


if __name__ == "__main__":
    main()
