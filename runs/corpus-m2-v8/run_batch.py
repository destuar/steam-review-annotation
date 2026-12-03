"""Experiment 4 V8 production Batch worker with durable progress and confidence."""
import argparse
import csv
import fcntl
import io
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/"runs/corpus-v9"))
import corpus as c
import validation_batch as validation

c.PROFILE = "experiment-4-v08"
c.WITH_CONFIDENCE = True
c.DATA = ROOT/".local/corpus-m2-v8"
c.ARCHIVE = HERE
c.CFG_HASH = "78f686f0d006cb518d1b83a7ef668417610a30925db0e1f79000aefc28c72b53"
c.GOLDS = {"results/m2/development.csv":"bb609cb67ac2620a49869f92ea4f90295337e036d1b99505634202aa5fd216b9",
           "results/m2/validation.csv":"a6efe01314395f7bb72be6cc92d16b53432d5b2016748484e1be00dc60f82abd"}
c.CAP = 150*c.DOLLAR
CHECK = c.DATA/"validation-batch"
REPORT = HERE/"validation-batch"
FINAL = ROOT/"results/corpus-m2-v8"


def records(path):
    with path.open(encoding="utf-8",newline="") as stream:
        return list(csv.DictReader(stream))


def prep(db):
    c.prepare(db)
    # Freeze an outcome-independent sample before inference.
    ids = [r[0] for r in db.execute("SELECT id FROM reviews")]
    order = sorted(ids,key=lambda uid:c.sha(("M2-test-100-20261202|"+uid).encode()))
    write_csv(HERE/"test-ids.csv",[{"review_id":uid} for uid in order[:100]])


def write_csv(path, rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = buf.getvalue().encode()
    if path.exists() and path.read_bytes()!=raw:
        raise ValueError(f"Different artifact already exists at {path}")
    c.atom(path,raw)


def client():
    from openai import OpenAI
    from credential import keychain
    return OpenAI(api_key=os.environ.get("OPENAI_CORPUS_API_KEY") or keychain(),
                  base_url="https://api.openai.com/v1",max_retries=0,timeout=90)


def check_batch(master):
    sys.path.insert(0,str(ROOT))
    from evaluate import score
    db = c.db_open(CHECK)
    validation.prepare_validation(db)
    with master:
        c.put(master,"validation_reserve",db.execute("SELECT SUM(ceiling) FROM reviews").fetchone()[0]*c.MAX_TRIES)
    if c.setting(db,"status")!="Complete":
        rc = c.operate(db,CHECK,client(),delay=12)
        if rc:
            raise ValueError("Check returned unresolved validation records")
    base = ROOT/"runs/experiment-4/versions/v08/validation/predictions.csv"
    if c.sha(base.read_bytes())!="1648f0ddaf1a9918a4cf8034f37ed753bf3221515155b91b9401e6dacf3fe38a":
        raise ValueError("V8 reference predictions changed")
    old = {r["id"]:r for r in records(base)}
    gold = {r["id"]:int(r["final_code"]) for r in records(ROOT/"results/m2/validation.csv")}
    pred, paired = {}, []
    for r in db.execute("SELECT * FROM reviews ORDER BY seq"):
        uid = r["id"]
        y,p = gold[uid],r["label"]
        assert r["state"]=="valid" and p in (0,1) and type(r["confidence"]) is int and 0<=r["confidence"]<=20
        assert r["response_id"] != old[uid]["response_id"] and int(old[uid]["gold"])==y
        pred[uid]=p
        paired.append(dict(id=uid,gold=y,sync_label=old[uid]["prediction"],batch_label=p,
                           sync_confidence=old[uid]["confidence"],batch_confidence=r["confidence"],response_id=r["response_id"]))
    assert pred.keys()==old.keys()==gold.keys() and len(pred)==100
    write_csv(REPORT/"comparison.csv",paired)
    upper,est,reserve=c.money(db)
    assert not reserve
    metrics=dict(label_agreement=sum(int(r["sync_label"])==r["batch_label"] for r in paired),
                 confidence_agreement=sum(int(r["sync_confidence"])==r["batch_confidence"] for r in paired),
                 original=score(gold,{uid:int(r["prediction"]) for uid,r in old.items()}),
                 batch=score(gold,pred),cost_usd=est/c.DOLLAR)
    c.atom(REPORT/"metrics.json",json.dumps(metrics,indent=2).encode()+b"\n")
    with master:
        c.put(master,"validation_upper",upper)
        c.put(master,"validation_estimate",est)
        c.put(master,"validation_reserve",0)
        c.put(master,"validation_ok",c.CFG_HASH)
    print(f'Batch validation matched {metrics["label_agreement"]}/100 labels; useful F1 {metrics["batch"]["per_class"]["useful"]["f1"]:.4f}',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["prepare","check","run","status","watch","export"])
    action=parser.parse_args().action
    os.umask(0o077)
    if action in ("status","watch","export") and not (c.DATA/"progress.sqlite3").exists():
        sys.exit("No production journal yet")
    db=c.db_open()
    if action in ("status","watch"):
        while True:
            if action=="watch" and sys.stdout.isatty():
                print("\033[2J\033[H",end="")
            print("Starfield · Experiment 4 V8",c.summary(db),sep="\n",flush=True)
            print("Last worker update",c.setting(db,"heartbeat","starting"),flush=True)
            if action=="status":return 0
            time.sleep(5)
    if action=="export":
        print(c.export(db,c.DATA))
        return 0
    with (c.DATA/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prep(db)
        if action=="prepare":
            print(c.summary(db))
            return 0
        if action=="check":
            check_batch(db)
            return 0
        if c.setting(db,"validation_ok")!=c.CFG_HASH:
            raise ValueError("Run the paired validation check for this V8 protocol first")
        rc=c.operate(db,c.DATA,client(),delay=15)
        if rc==0:
            saved=c.export(db,c.DATA)
            if db.execute("SELECT COUNT(*) FROM reviews WHERE state='valid' AND confidence BETWEEN 0 AND 20").fetchone()[0]!=118663:
                raise ValueError("Incomplete verified corpus")
            c.atom(FINAL/"labels.csv",saved.read_bytes())
        return rc


if __name__=="__main__":
    sys.exit(main())
