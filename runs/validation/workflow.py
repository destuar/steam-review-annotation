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
    batches = []
    for version in VERSIONS:
        folder, prompt, cfg = materials(version, study, inputs)
        folder.mkdir(exist_ok=True)
        runner.publish(folder / "prompt.txt", prompt)
        runner.publish(folder / "config.json", json_bytes(cfg))
        if (folder / "predictions.csv").is_file() and (folder / "attempts.jsonl").is_file():
            # A pulled archive can be verified and reused without a local journal or API key.
            read_predictions(version, study, inputs, study["draw"]["main"], Path.read_bytes)
            continue
        batches.append(folder)
    if not batches:
        print("Verified all 15 archived prediction files. No API requests were needed.")
        return
    key = runner.project_key()

    def collect(folder):
        runner.main(folder, INPUTS, key)
        print(f"Completed {folder.name}", flush=True)

    # Versions have separate journals. Each visits the frozen reviews in order.
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(collect, batches))


def read_predictions(version, study, inputs, rows, read_artifact):
    folder, prompt, cfg = materials(version, study, inputs)
    if read_artifact(folder / "prompt.txt") != prompt or read_artifact(folder / "config.json") != json_bytes(cfg):
        raise ValueError(f"{version} differs from the frozen experiment.")
    audit = [json.loads(line) for line in read_artifact(folder / "attempts.jsonl").splitlines()]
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
    data = read_artifact(folder / "predictions.csv")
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
    history = committed(ROOT / "runs/prompt-history.csv", EXTENDED_FAMILY_COMMIT)
    development = {r["version"]: r for r in csv.DictReader(io.StringIO(history.decode()))}
    if tuple(development) != VERSIONS:
        raise ValueError("Development history does not cover the 15 versions in order.")
    gold_hash = evaluate.digest(require_lock(GOLD))
    bands = {}
    for row in rows:
        bands.setdefault(row["band"], []).append(row["id"])
    rng = random.Random(33206)
    draws = [[uid for group in bands.values() for uid in rng.choices(group, k=len(group))]
             for _ in range(2000)]
    table, details, boot, observed = [], {}, {}, {}
    for version in VERSIONS:
        pred, fingerprint = read_predictions(version, study, inputs, rows, require_lock)
        valid = {uid: value for uid, value in pred.items() if value is not None}
        metrics = evaluate.score({uid: gold[uid] for uid in valid}, valid) if valid else None
        useful = metrics["per_class"]["useful"] if metrics else {}
        complete = len(valid) == len(gold)
        samples = [f1(gold, pred, ids) for ids in draws] if complete else [None] * len(draws)
        boot[version] = samples
        lo, hi = interval(samples)
        observed[version] = useful.get("f1") if complete else None
        dev_f1 = float(development[version]["useful_f1"])
        _, prompt, _ = materials(version, study, inputs)
        prompt_hash = evaluate.digest(prompt)
        if prompt_hash != development[version]["prompt_sha256"]:
            raise ValueError(f"{version} differs from the indexed development prompt.")
        (tn, fp), (fn, tp) = metrics["confusion"]["counts"] if metrics else [[0, 0], [0, 0]]
        table.append([version, len(gold), len(valid), useful.get("precision"), useful.get("recall"),
                      observed[version], lo, hi, dev_f1,
                      observed[version] - dev_f1 if observed[version] is not None else None,
                      tn, fp, fn, tp, metrics["accuracy"] if metrics else None,
                      metrics["macro_f1"] if metrics else None])
        details[version] = {"version": version, "study": study["id"], "n": len(gold),
                            "valid": len(valid), "gold_useful": sum(gold.values()), "gold_sha256": gold_hash,
                            "prompt_sha256": prompt_hash, "predictions_sha256": fingerprint,
                            "covered_metrics": metrics, "useful_f1": observed[version],
                            "useful_f1_bootstrap_95": [lo, hi], "development_useful_f1": dev_f1,
                            "invalid_ids": [uid for uid in gold if uid not in valid]}

    def paired_change(version):
        diffs = [b - a if a is not None and b is not None else None
                 for a, b in zip(boot["v1"], boot[version])]
        a, b = observed["v1"], observed[version]
        return {"difference": b - a if a is not None and b is not None else None,
                "paired_bootstrap_95": interval(diffs),
                "defined_paired_replicates": sum(d is not None for d in diffs)}

    primary = paired_change("v6")
    report = {"study": study["id"], "family_commit": FAMILY_COMMIT,
              "extended_family_commit": EXTENDED_FAMILY_COMMIT, "gold_sha256": gold_hash,
              "inputs_sha256": evaluate.digest(inputs), "gold_useful": sum(gold.values()), "versions": details,
              "v6_minus_v1_useful_f1": primary["difference"], "paired_bootstrap_95": primary["paired_bootstrap_95"],
              "defined_paired_replicates": primary["defined_paired_replicates"],
              "primary_v6_minus_v1": primary, "secondary_v15_minus_v1": paired_change("v15"),
              "bootstrap_replicates": len(draws), "bootstrap_seed": 33206, "bootstrap_strata": "playtime band"}
    for version, detail in details.items():
        runner.publish(HERE / ("validation-sol-6.2-" + version) / "metrics.json", json_bytes(detail))
    runner.publish(HERE / "metrics.json", json_bytes(report))
    runner.publish(HERE / "scores.csv", csv_bytes(
        ["version", "n", "valid", "covered_useful_precision", "covered_useful_recall", "useful_f1",
         "lower_95", "upper_95", "development_useful_f1", "validation_minus_development_f1",
         "true_negatives", "false_positives", "false_negatives", "true_positives",
         "covered_accuracy", "covered_macro_f1"], table))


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
