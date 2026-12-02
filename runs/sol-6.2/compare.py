"""Replay the Checkpoint 2 comparison from locked, recorded API outputs (offline)."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT))
import evaluate
from run import current, read_json


def save(path, text):
    data = text.encode()
    if path.exists():
        if data != path.read_bytes():
            raise ValueError(f"Existing {path.name} differs from this replay.")
    else:
        evaluate.write_new(path,data)


def condition(gold, pred):
    covered = {uid:gold[uid] for uid in pred}
    binary = evaluate.score(covered,pred) if covered else None
    correct = sum(gold[uid]==value for uid,value in pred.items())
    return {"coverage":len(pred)/len(gold),"valid":len(pred),"invalid":len(gold)-len(pred),
            "invalid_by_gold":{str(i):sum(y==i and uid not in pred for uid,y in gold.items()) for i in (0,1)},
            "all_n":len(gold),"all_correct":correct,"all_accuracy":correct/len(gold),
            "accuracy_wilson_95":evaluate.wilson(correct,len(gold)),
            "predicted_useful":sum(pred.values()),"covered_metrics":binary}


def main(version="v1"):
    paired = version != "v1"
    run_dir = HERE if not paired else HERE.with_name("sol-6.2-"+version)
    protocol,phase=current()
    config=read_json(run_dir/"config.json")
    if phase!="main" or config["study"]!=protocol["id"]:
        raise ValueError("Wrong active study.")
    zpath=ROOT/"results/gold/research.zip"
    gold=evaluate.load_gold(zpath,protocol)
    inputs=[json.loads(line) for line in (HERE/"inputs.jsonl").read_bytes().splitlines()]
    ids=[r["id"] for r in inputs]
    pred_bytes=(run_dir/"predictions.csv").read_bytes()
    fields=csv.DictReader(io.StringIO(pred_bytes.decode()))
    rows=list(fields)
    if fields.fieldnames!=["id","prediction"] or [r["id"] for r in rows]!=ids or set(gold)!=set(ids):
        raise ValueError("Prediction IDs differ from the evaluation sample.")
    if any(r["prediction"] not in ("","0","1") or None in r for r in rows):
        raise ValueError("Unexpected prediction format.")
    pred={r["id"]:int(r["prediction"]) for r in rows if r["prediction"]!=""}
    attempts=[json.loads(line) for line in (run_dir/"attempts.jsonl").read_bytes().splitlines()]
    all_terminal=[e for e in attempts if e["outcome"] in ("valid","invalid")]
    if [e["id"] for e in all_terminal]!=ids or any(e["prediction"]!=pred.get(e["id"]) for e in all_terminal):
        raise ValueError("Locked predictions disagree with the recorded responses.")
    prompt=(run_dir/"prompt.txt").read_text()
    if (evaluate.digest((HERE/"inputs.jsonl").read_bytes())!=config["inputs_sha256"]
            or evaluate.digest((run_dir/"prompt.txt").read_bytes())!=config["prompt_sha256"]):
        raise ValueError("Frozen prompt or inputs changed.")
    for row,event in zip(inputs,all_terminal):
        request={**config["request"],"instructions":prompt,"input":row["text"]}
        body=(json.dumps(request,ensure_ascii=False,separators=(",",":"))+"\n").encode()
        if hashlib.sha256(body).hexdigest()!=event["request_sha256"]:
            raise ValueError("Logged request differs from the text-only protocol.")
    if len(pred)==len(gold):
        assert evaluate.load_predictions(pred_bytes,gold)==pred
    with (ROOT/"results/gold/final-codes.csv").open(newline="") as f:
        originals=list(csv.DictReader(f))
    if len(originals)!=len(gold) or {r["id"]:int(r["final_code"]) for r in originals}!=gold:
        raise ValueError("The final codes CSV differs from the research bundle.")
    grouped={}
    for key,agree in [("unanimous",True),("split",False)]:
        subset=[r["id"] for r in originals if (len({r["diego"],r["chen"],r["ninja"]})==1)==agree]
        grouped[key]={"correct":sum(pred.get(uid)==gold[uid] for uid in subset),"n":len(subset)}
    if paired:
        previous_version = f"v{int(version[1:]) - 1}"
        previous_dir = HERE if previous_version=="v1" else HERE.with_name("sol-6.2-"+previous_version)
        previous_bytes = (previous_dir/"predictions.csv").read_bytes()
        previous = evaluate.load_predictions(previous_bytes,gold)
        transitions = Counter()
    name={0:"TN",1:"TP"}
    out=io.StringIO(newline="")
    table=csv.writer(out,lineterminator="\n")
    if paired:
        table.writerow(["id","gold",previous_version+"_prediction",version+"_prediction",previous_version+"_outcome",version+"_outcome"])
    else:
        table.writerow(["id","gold","constant_0","sol_prediction","sol_outcome"])
    example_ids={}
    for uid in ids:
        y, guess=gold[uid],pred.get(uid)
        kind=("invalid" if guess is None else name[y] if y==guess else "FP" if guess else "FN")
        if paired:
            prior = previous[uid]
            prior_kind = name[y] if y==prior else "FP" if prior else "FN"
            transitions[(prior_kind,kind)] += 1
            table.writerow([uid,y,prior,guess,prior_kind,kind])
        else:
            table.writerow([uid,y,0,guess,kind])
        example_ids.setdefault(kind,uid)
    tokens={field:sum((e.get("usage") or {}).get(field,0) for e in all_terminal) for field in ("input_tokens","output_tokens","total_tokens")}
    reference=condition(gold,{uid:0 for uid in ids})
    sol=condition(gold,pred)
    metrics={"study":config["study"],"codebook":config["codebook_version"],
             "gold_archive_sha256":evaluate.digest(zpath.read_bytes()),"predictions_sha256":evaluate.digest(pred_bytes),
             "gold_support":dict(sorted(Counter(gold.values()).items())),
             "constant_0":reference,"sol":sol,
             "accuracy_difference_percentage_points":round((sol["all_accuracy"]-reference["all_accuracy"])*100,10),
             "descriptive_by_human_agreement":grouped,"first_example_ids":example_ids,"inference":{
                 "requested_model":config["request"]["model"],"returned_models":sorted({e["model"] for e in all_terminal}),
                 "first_response_request_utc":min(e["started_utc"] for e in all_terminal),
                 "last_response_received_utc":max(e["finished_utc"] for e in all_terminal),
                 "attempt_counts":dict(Counter(e["outcome"] for e in attempts)),
                 "error_counts":dict(Counter(e["error_code"] for e in attempts if e.get("error_code"))),
                 "usage_on_completed_http_responses":tokens}}
    if paired:
        metrics[previous_version+"_predictions_sha256"] = evaluate.digest(previous_bytes)
        metrics["paired_outcomes"] = [{previous_version:a,version:b,"count":n} for (a,b),n in sorted(transitions.items())]
    save(run_dir/"comparison.csv",out.getvalue())
    save(run_dir/"metrics.json",json.dumps(metrics,indent=2,allow_nan=False)+"\n")
    print(f"{sol['all_correct']}/{len(gold)} correct. Coverage {len(pred)}/{len(gold)}.")


if __name__=="__main__":
    versions = ["v1"] + sorted((p.parent.name.split("-")[-1] for p in HERE.parent.glob("sol-6.2-v[0-9]*/config.json")
                                if p.parent.name.split("-")[-1][1:].isdigit()), key=lambda v: int(v[1:]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version",choices=versions,default="v1")
    version = parser.parse_args().version
    main(version)
