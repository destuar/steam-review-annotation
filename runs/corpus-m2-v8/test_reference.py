"""Rebuild the human test reference, or score the archived predictions offline."""
import argparse
import csv
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from evaluate import digest, score, write_new
from run import check_final, frozen_test_assignment, json_bytes, read_json, round_dir

RESULTS = ROOT / "results/corpus-m2-v8"
TEST = RESULTS / "test"


def save_or_verify(name, data):
    path = TEST / name
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Rebuilt {name} differs from the saved artifact.")
    else:
        write_new(path, data)


def csv_bytes(header, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode()


def freeze():
    from openpyxl import load_workbook

    study, phase = frozen_test_assignment()
    units = {u["id"]: u["text"] for u in study["draw"][phase]}
    raters = study["plan"]["names"]
    votes = {}
    hashes = {}
    for slot, name in enumerate(raters):
        path = round_dir(study["id"], phase) / "returns" / f"rater-{slot+1}.json"
        ret = read_json(path)
        check_final(study, phase, slot, ret)
        votes[name] = {a["id"]: a for a in ret["answers"]}
        hashes[name] = digest(path.read_bytes())
    diego_path = round_dir(study["id"], phase) / "returns" / "rater-1.json"
    original = read_json(diego_path)
    amendment = original.pop("amendment")
    revised_codes = {}
    for answer in original["answers"]:
        if "previous_label" in answer:
            revised_codes[answer["id"]] = answer["label"]
            answer["label"] = answer.pop("previous_label")
    if digest(json_bytes(original)) != amendment["original_return_sha256"]:
        raise ValueError("The pre-discussion Diego ratings do not match their recorded hash.")
    current = {uid: [votes[n][uid]["label"] for n in raters] for uid in units}
    independent = {uid: [votes[n][uid].get("previous_label", votes[n][uid]["label"]) for n in raters]
                   for uid in units}
    flags = {uid: [n for n in raters if votes[n][uid]["flag"]] for uid in units}
    queue = {uid for uid in units if len(set(independent[uid])) > 1 or flags[uid]}
    path = TEST / "reconciliation.xlsx"
    book = load_workbook(path, read_only=True, data_only=False)
    decisions = {}
    try:
        sheet = book["Reconciliation"]
        rows = sheet.iter_rows(min_row=5, values_only=True)
        if list(next(rows)) != ["Review ID", "Review text", *raters, "Majority", "Team code", "Decision reason", "Flags and rater notes"]:
            raise ValueError("Unexpected reconciliation columns.")
        for row_num, row in enumerate(rows, 6):
            if all(v is None for v in row):
                continue
            uid, text = row[:2]
            if uid not in queue or uid in decisions or text != units[uid] or list(row[2:5]) != independent[uid]:
                raise ValueError(f"Review or original votes mismatch at row {row_num}.")
            if type(row[6]) not in (int, str) or str(row[6]) not in {"0", "1"}:
                raise ValueError(f"Missing or invalid team code at row {row_num}.")
            decisions[uid] = int(row[6]), row_num, row[7]
    finally:
        book.close()
    if set(decisions) != queue or not revised_codes.keys() <= decisions.keys():
        raise ValueError("Reconciliation must cover all split or flagged reviews.")
    rows = []
    for uid, labels in independent.items():
        majority = int(sum(labels) >= 2)
        final, row_num, reason = decisions.get(uid, (majority, None, None))
        source = "workbook_team_code" if uid in decisions else "original_unanimous"
        if uid in revised_codes:
            final = revised_codes[uid]
            source = "diego_text_review"
            reason = amendment["basis"]
        rows.append([uid, *current[uid], majority, ",".join(flags[uid]), row_num, reason, source, final])
    gold = csv_bytes(["review_id", *[n.lower() for n in raters], "original_majority", "flagged_by",
                      "workbook_row", "decision_reason", "decision_source", "final_code"], rows)
    save_or_verify("gold.csv", gold)
    lock = {"study_id": study["id"], "codebook_version": study["rounds"][phase]["version"],
            "return_sha256": hashes, "reconciliation_xlsx_sha256": digest(path.read_bytes()),
            "test_reviews_sha256": digest((HERE / "test-reviews.csv").read_bytes()),
            "gold_sha256": digest(gold), "n": len(rows), "workbook_decisions": len(decisions),
            "text_review_amendments": len(revised_codes), "amendment": amendment}
    save_or_verify("gold-lock.json", (json.dumps(lock, indent=2)+"\n").encode())


def score_archive():
    lock = read_json(TEST / "gold-lock.json")
    gold_path = TEST / "gold.csv"
    if digest(gold_path.read_bytes()) != lock["gold_sha256"]:
        raise ValueError("Human reference differs from its lock.")
    with gold_path.open(encoding="utf-8", newline="") as stream:
        gold = {r["review_id"]: int(r["final_code"]) for r in csv.DictReader(stream)}
    if len(gold) != lock["n"]:
        raise ValueError("Incomplete gold.")
    archive = RESULTS / "labels.csv"
    summary = read_json(RESULTS / "run-summary.json")
    if digest(archive.read_bytes()) != summary["labels_sha256"]:
        raise ValueError("Predictions differ from the audited production export.")
    matched = {}
    with archive.open(encoding="utf-8", newline="") as stream:
        for r in csv.DictReader(stream):
            uid = r["review_id"]
            if uid in gold:
                if (uid in matched or r["status"] != "valid" or r["prompt"] != summary["prompt"]
                        or r["label_source"] != "model" or r["label"] not in ("0","1")):
                    raise ValueError(f"Invalid archived prediction for {uid}.")
                matched[uid] = int(r["label"]), int(r["confidence"]), r["response_id"]
    if matched.keys() != gold.keys():
        raise ValueError("Prediction IDs do not cover all test reviews.")
    pairs = [[uid, label, *matched[uid]] for uid, label in gold.items()]
    save_or_verify("comparison.csv", csv_bytes(["review_id","final_code","prediction","confidence","response_id"], pairs))
    report = {"prompt": summary["prompt"], "prompt_sha256": summary["prompt_sha256"],
              "production_labels_sha256": summary["labels_sha256"], "gold_sha256": lock["gold_sha256"],
              "reference_note": lock["amendment"]["basis"] + " " + lock["amendment"]["selection"],
              "metrics": score(gold, {uid: r[0] for uid, r in matched.items()})}
    save_or_verify("metrics.json", (json.dumps(report, indent=2)+"\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "score"])
    if parser.parse_args().action == "freeze":
        freeze()
    else:
        score_archive()
