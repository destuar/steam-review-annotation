"""Prepare blinded inputs and compare fixed binary model predictions with human gold."""
import argparse
import csv
import hashlib
import io
import json
import math
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from run import check_final, current, read_json


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)


def export_inputs(protocol, out):
    if "main" not in protocol["rounds"]:
        raise ValueError("Release the main codebook before preparing evaluation inputs.")
    rows = protocol["draw"]["main"]
    lines = [json.dumps({"id":r["id"],"text":r["text"]},ensure_ascii=False) for r in rows]
    write_new(out, ("\n".join(lines)+"\n").encode())
    print(f"Wrote {len(rows)} blinded review texts to {out}.")


def load_gold(path, protocol):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            study = json.loads(z.read("study-backup.json"))
    else:
        study = read_json(path)
    if study.get("id") != protocol["id"] or study.get("frameFingerprint") != protocol["frameFingerprint"]:
        raise ValueError("The research export is from a different study or frame.")
    if study["draw"]["main"] != protocol["draw"]["main"]:
        raise ValueError("The main sample differs from the frozen checkout.")
    r, frozen = study["rounds"]["main"], protocol["rounds"]["main"]
    if any(r[k] != frozen[k] for k in ("version","book","tokens","frozen")):
        raise ValueError("The main protocol does not match the frozen checkout.")
    if len(r["returns"]) != 3 or not all(r["returns"]):
        raise ValueError("All three finalized human returns are required.")
    votes = []
    for i, ret in enumerate(r["returns"]):
        check_final(protocol,"main",i,ret)
        votes.append({a["id"]:a for a in ret["answers"]})
    result = {}
    for unit in study["draw"]["main"]:
        uid = unit["id"]
        three = [m[uid] for m in votes]
        labels = {v["label"] for v in three}
        if len(labels) == 1 and not any(v["flag"] for v in three):
            result[uid] = three[0]["label"]
        else:
            d = r["decisions"].get(uid)
            if not d or type(d["label"]) is not int or d["label"] not in (0,1) or not d["by"].strip() or not d["reason"].strip():
                raise ValueError(f"Unresolved review {uid}. Complete adjudication before scoring.")
            result[uid] = d["label"]
    return result


def load_predictions(data, gold):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"),newline=""))
    if reader.fieldnames != ["id","prediction"]:
        raise ValueError("Expected the CSV header id,prediction.")
    result = {}
    for line in reader:
        uid, label = line["id"], line["prediction"]
        if uid not in gold or uid in result or label not in ("0","1") or None in line:
            raise ValueError(f"Unexpected ID, repeated row or invalid binary prediction at CSV line {reader.line_num}.")
        result[uid] = int(label)
    missing = gold.keys() - result.keys()
    if missing:
        raise ValueError(f"Missing predictions for {len(missing)} reviews, including {min(missing)}.")
    return result


def ratio(a,b):
    return a/b if b else None


def wilson(successes,n):
    z = 1.959963984540054
    p = successes/n
    center = (p+z*z/(2*n))/(1+z*z/n)
    half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0,center-half),min(1,center+half)]


def score(gold, predictions):
    matrix = [[0,0],[0,0]]
    for uid, target in gold.items():
        matrix[target][predictions[uid]] += 1
    n = len(gold)
    correct = matrix[0][0]+matrix[1][1]
    classes = {}
    for i,name in enumerate(("non_useful","useful")):
        tp,fn,fp = matrix[i][i],matrix[i][1-i],matrix[1-i][i]
        classes[name] = {"support":tp+fn,"predicted":tp+fp,"precision":ratio(tp,tp+fp),
                         "recall":ratio(tp,tp+fn),"f1":ratio(2*tp,2*tp+fn+fp)}
    present = all(c["support"] for c in classes.values())
    return {"n":n,"correct":correct,"accuracy":correct/n,"accuracy_wilson_95":wilson(correct,n),
            "confusion":{"order":["non_useful","useful"],"rows":"human gold","columns":"model","counts":matrix},
            "per_class":classes,"macro_f1":sum(c["f1"] for c in classes.values())/2 if present else None,
            "observed_majority_class_accuracy":max(map(sum,matrix))/n,
            "interval_note":"Approximate review-level Wilson interval; ignores stratification and repeated wording.",
            "undefined_note":"Undefined ratios are null. Macro-F1 requires both classes in the human gold set."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cmds=parser.add_subparsers(dest="action",required=True)
    inputs=cmds.add_parser("inputs",help="Write label-free inputs from the frozen main sample")
    inputs.add_argument("--out",type=Path,required=True)
    scoring=cmds.add_parser("score",help="Score one complete prediction file against adjudicated human gold")
    scoring.add_argument("--gold",type=Path,required=True,help="Completed study backup JSON or research ZIP")
    scoring.add_argument("--predictions",type=Path,required=True,help="CSV with id,prediction; 0 or 1 per review")
    scoring.add_argument("--model",required=True,help="Provider/model version or checkpoint")
    scoring.add_argument("--prompt",type=Path,required=True,help="Exact fixed prompt template")
    scoring.add_argument("--settings",required=True,help="Inference settings and model run date")
    scoring.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    try:
        active=current()
        if not active:
            raise ValueError("Pull a released main round first.")
        protocol,phase=active
        if phase!="main":
            raise ValueError("Evaluation uses the released main round.")
        if args.action=="inputs":
            return export_inputs(protocol,args.out)
        gold=load_gold(args.gold,protocol)
        pred_bytes=args.predictions.read_bytes()
        predictions=load_predictions(pred_bytes,gold)
        metrics=score(gold,predictions)
        prompt=args.prompt.read_bytes()
        report={"study":protocol["id"],"frame_sha256":protocol["frameFingerprint"],
                "codebook_version":protocol["rounds"]["main"]["version"],"scored_utc":datetime.now(timezone.utc).isoformat(),
                "model":args.model,"settings":args.settings,"prompt_sha256":digest(prompt),
                "predictions_sha256":digest(pred_bytes),"gold_labels_sha256":digest(json.dumps(gold,sort_keys=True).encode()),
                "metrics":metrics}
        write_new(args.out,(json.dumps(report,indent=2,allow_nan=False)+"\n").encode())
        print(f'{metrics["correct"]}/{metrics["n"]} correct ({metrics["accuracy"]:.1%}). Full report in {args.out}.')
    except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile) as e:
        parser.exit(1,f"Evaluation could not finish: {e}\n")


if __name__=="__main__":
    main()
