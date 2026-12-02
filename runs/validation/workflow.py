"""Lock majority gold, collect blinded validation responses, then score the 15 frozen versions."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import io
import json
from pathlib import Path
import random
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import evaluate
from run import check_final, current, json_bytes, round_dir

FAMILY_COMMIT = "40a7e215563e43cf5e6e71c5dadb531a3b8ad309"
EXTENDED_FAMILY_COMMIT = "5564881b994b1bf5f40a9d81c2304edcc522ef4d"
ORIGINAL_VERSIONS = tuple(f"v{i}" for i in range(1, 7))
VERSIONS = tuple(f"v{i}" for i in range(1, 16))
GOLD = HERE / "gold.csv"
INPUTS = HERE / "inputs.jsonl"
BASE = ROOT / "runs/sol-6.2"
spec = importlib.util.spec_from_file_location("sol_request_runner", BASE / "run.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def committed(path, revision="HEAD"):
    relative = path.relative_to(ROOT).as_posix()
    result = subprocess.run(["git", "show", f"{revision}:{relative}"], cwd=ROOT, capture_output=True)
    if result.returncode:
        raise ValueError(f"Missing committed artifact {relative}.")
    return result.stdout


def require_lock(path):
    frozen = committed(path)
    if frozen != path.read_bytes():
        raise ValueError(f"Commit the final contents of {path.relative_to(ROOT)} first.")
    return frozen


def csv_bytes(fields, rows):
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(fields)
    writer.writerows(rows)
    return buffer.getvalue().encode()


def majority(study):
    folder = round_dir(study["id"], "main") / "returns"
    votes = []
    for slot in range(3):
        ret = json.loads(require_lock(folder / f"rater-{slot + 1}.json"))
        check_final(study, "main", slot, ret)
        votes.append({a["id"]: a["label"] for a in ret["answers"]})
    rows = []
    gold = {}
    for row in study["draw"]["main"]:
        uid = row["id"]
        triple = [v[uid] for v in votes]
        gold[uid] = int(sum(triple) >= 2)
        rows.append([uid, *triple, gold[uid]])
    data = csv_bytes(["id", *[n.lower() for n in study["plan"]["names"]], "final_code"], rows)
    return data, gold


def materials(version, study, inputs):
    source = BASE if version == "v1" else BASE.with_name("sol-6.2-" + version)
    snapshot = FAMILY_COMMIT if version in ORIGINAL_VERSIONS else EXTENDED_FAMILY_COMMIT
    prompt = committed(source / "prompt.txt", snapshot)
    cfg = json.loads(committed(source / "config.json", snapshot))
    if evaluate.digest(prompt) != cfg["prompt_sha256"]:
        raise ValueError("Frozen prompt hash mismatch.")
    cfg.update(study=study["id"], inputs_sha256=evaluate.digest(inputs))
    return HERE / ("validation-sol-6.2-" + version), prompt, cfg


def predict(study, inputs):
    runner.publish(INPUTS, inputs)
    key = runner.project_key()
    batches = []
    for version in VERSIONS:
        folder, prompt, cfg = materials(version, study, inputs)
        folder.mkdir(exist_ok=True)
        runner.publish(folder / "prompt.txt", prompt)
        runner.publish(folder / "config.json", json_bytes(cfg))
        batches.append(folder)

    def collect(folder):
        runner.main(folder, INPUTS, key)
        print(f"Completed {folder.name}", flush=True)

    # Versions have separate journals. Each visits the frozen reviews in order.
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(collect, batches))


def locked_predictions(version, study, inputs, rows):
    folder, prompt, cfg = materials(version, study, inputs)
    if require_lock(folder / "prompt.txt") != prompt or require_lock(folder / "config.json") != json_bytes(cfg):
        raise ValueError(f"{version} differs from the frozen experiment.")
    audit = [json.loads(line) for line in require_lock(folder / "attempts.jsonl").splitlines()]
    events = [e for e in audit if e["outcome"] in ("valid", "invalid")]
    if [e["id"] for e in events] != [row["id"] for row in rows]:
        raise ValueError(f"{version} has incomplete or unordered responses.")
    pairs = []
    for row, event in zip(rows, events):
        body = runner.encoded({**cfg["request"], "instructions": prompt.decode(), "input": row["text"]})
        if event["request_sha256"] != evaluate.digest(body) or event["protocol_sha256"] != evaluate.digest(json_bytes(cfg)):
            raise ValueError(f"{version} request or protocol hash mismatch.")
        label = event["prediction"]
        if event["outcome"] == "valid":
            visible = json.loads(event["output_text"])
            if type(label) is not int or label not in (0, 1) or visible != {"label": label}:
                raise ValueError("Invalid binary response in audit.")
        elif label is not None:
            raise ValueError("Invalid response has a label.")
        pairs.append((row["id"], label))
    data = require_lock(folder / "predictions.csv")
    if data != csv_bytes(["id","prediction"], pairs):
        raise ValueError(f"{version} predictions differ from recorded responses.")
    return dict(pairs), evaluate.digest(data)


def f1(gold, pred, ids):
    tp = fp = fn = 0
    for uid in ids:
        p, y = pred[uid], gold[uid]
        tp += p == y == 1
        fp += p == 1 and y == 0
        fn += p == 0 and y == 1
    return evaluate.ratio(2 * tp, 2 * tp + fp + fn)


def interval(values):
    valid = sorted(v for v in values if v is not None)
    if len(valid) < .95 * len(values):
        return [None, None]
    def quantile(p):
        pos = (len(valid) - 1) * p
        low = int(pos)
        return valid[low] + (valid[min(low + 1, len(valid) - 1)] - valid[low]) * (pos - low)
    return [quantile(.025), quantile(.975)]


def score_all(study, gold, inputs):
    rows = study["draw"]["main"]
    if require_lock(INPUTS) != inputs:
        raise ValueError("Locked inputs differ from the validation assignment.")
    bands = {}
    for row in rows:
        bands.setdefault(row["band"], []).append(row["id"])
    rng = random.Random(33206)
    draws = [[uid for group in bands.values() for uid in rng.choices(group, k=len(group))]
             for _ in range(2000)]
    table, details, boot = [], {}, {}
    for version in VERSIONS:
        pred, fingerprint = locked_predictions(version, study, inputs, rows)
        valid = {uid: value for uid, value in pred.items() if value is not None}
        metrics = evaluate.score({uid: gold[uid] for uid in valid}, valid) if valid else None
        useful = metrics["per_class"]["useful"] if metrics else {}
        complete = len(valid) == len(gold)
        samples = [f1(gold, pred, ids) for ids in draws] if complete else [None] * len(draws)
        boot[version] = samples
        lo, hi = interval(samples)
        table.append([version, len(gold), len(valid), useful.get("precision"), useful.get("recall"),
                      useful.get("f1") if complete else None, lo, hi])
        details[version] = {"predictions_sha256": fingerprint, "covered_metrics": metrics,
                            "invalid_ids": [uid for uid in gold if uid not in valid]}
    observed = {r[0]: r[5] for r in table}
    diffs = [b-a if a is not None and b is not None else None for a,b in zip(boot["v1"], boot["v6"])]
    delta = observed["v6"] - observed["v1"] if all(observed[v] is not None for v in ("v1","v6")) else None
    report = {"study": study["id"], "family_commit": FAMILY_COMMIT, "gold_sha256": evaluate.digest(GOLD.read_bytes()),
              "inputs_sha256": evaluate.digest(inputs), "gold_useful": sum(gold.values()), "versions": details,
              "v6_minus_v1_useful_f1": delta, "paired_bootstrap_95": interval(diffs),
              "bootstrap_replicates": len(draws), "defined_paired_replicates": sum(d is not None for d in diffs)}
    runner.publish(HERE / "metrics.json", json_bytes(report))
    runner.publish(HERE / "scores.csv", csv_bytes(
        ["version","n","valid","covered_useful_precision","covered_useful_recall","useful_f1","lower_95","upper_95"], table))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("gold","predict","score"))
    args = parser.parse_args()
    study, _ = current(validation=True)
    require_lock(round_dir(study["id"], "main") / "protocol.json")
    gold_bytes, gold = majority(study)
    if args.action == "gold":
        runner.publish(GOLD, gold_bytes)
        print(f"Locked majority labels for {len(gold)} reviews in {GOLD.name}. Commit this file before inference.")
        return
    if require_lock(GOLD) != gold_bytes:
        raise ValueError("Gold differs from the three finalized votes.")
    inputs = b"".join(runner.encoded({"id": row["id"], "text": row["text"]}) for row in study["draw"]["main"])
    if args.action == "predict":
        predict(study, inputs)
    else:
        score_all(study, gold, inputs)
        print("Wrote scores.csv and metrics.json for all 15 frozen versions.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, TypeError, KeyError) as exc:
        sys.exit(str(exc))
