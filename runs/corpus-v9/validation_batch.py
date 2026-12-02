"""Compare V9 Batch with the original synchronous V9 run on the frozen validation set."""
import csv
import fcntl
import io
import json
import os
from pathlib import Path
import sys

import corpus as c

BASE = c.DATA / "validation-batch"
REPORT = c.HERE / "validation-batch"
SAMPLE = c.ROOT / "runs/validation/inputs.jsonl"


def prepare_validation(db):
    cfg = json.loads((c.ARCHIVE/"config.json").read_bytes())
    request = c.archived_request()
    raw = SAMPLE.read_bytes()
    if c.sha(raw) != cfg["inputs_sha256"]:
        raise ValueError("Validation input hash mismatch.")
    if c.setting(db,"config"):
        if c.setting(db,"config") != c.CFG_HASH:
            raise ValueError("Different validation protocol in journal.")
        return
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows)!=100 or len({r["id"] for r in rows})!=100 or any(set(r)!={"id","text"} for r in rows):
        raise ValueError("Expected the frozen 100 label-free validation records.")
    with db:
        for r in rows:
            bound=(len(c.encoded({**request,"input":r["text"]}))+2048)*c.INPUT_UPPER+request["max_output_tokens"]*c.OUTPUT
            db.execute("INSERT INTO reviews(id,text,ceiling) VALUES(?,?,?)",(r["id"],r["text"],bound))
        c.put(db,"config",c.CFG_HASH)
        c.put(db,"run",c.uuid.uuid4().hex)
        c.put(db,"chunk",100)
        c.put(db,"pilot",100)
        c.put(db,"cap",c.CAP)


def score(db):
    sys.path.insert(0,str(c.ROOT))
    from evaluate import score as metrics
    with (c.ARCHIVE/"predictions.csv").open() as f:
        original={r["id"]:int(r["prediction"]) for r in csv.DictReader(f)}
    gold_file=c.ROOT/"runs/validation/gold.csv"
    if c.sha(gold_file.read_bytes())!=c.GOLDS["runs/validation/gold.csv"]:
        raise ValueError("Gold differs from the frozen majority reference.")
    with gold_file.open() as f:
        gold={r["id"]:int(r["final_code"]) for r in csv.DictReader(f)}
    batch={r["id"]:r["label"] for r in db.execute("SELECT id,label FROM reviews WHERE state='valid' ORDER BY seq")}
    if batch.keys()!=gold.keys() or gold.keys()!=original.keys() or len(batch)!=100:
        raise ValueError("Validation comparison requires complete paired predictions.")
    old,new=metrics(gold,original),metrics(gold,batch)
    changes=[uid for uid in gold if original[uid]!=batch[uid]]
    improved=sum(batch[uid]==gold[uid] for uid in changes)
    before,after=old["per_class"]["useful"]["f1"],new["per_class"]["useful"]["f1"]
    jobs=[dict(r) for r in db.execute("SELECT tag,remote_id,remote_status,estimate,upper_cost FROM jobs ORDER BY id")]
    report={"study":json.loads((c.ARCHIVE/"config.json").read_bytes())["study"], "model":c.MODEL,
            "prompt_sha256":c.sha((c.ARCHIVE/"prompt.txt").read_bytes()),"config_sha256":c.CFG_HASH,
            "inputs_sha256":c.sha(SAMPLE.read_bytes()),"gold_sha256":c.sha(gold_file.read_bytes()),
            "original_predictions_sha256":c.sha((c.ARCHIVE/"predictions.csv").read_bytes()),
            "n":len(gold),"agreement":len(gold)-len(changes),"changed_ids":changes,"corrected":improved,
            "new_errors":len(changes)-improved,"original":old,"batch":new,"batch_minus_original_f1":after-before,
            "provider_batches":jobs}
    c.atom(REPORT/"metrics.json",json.dumps(report,indent=2,allow_nan=False).encode()+b"\n")
    buf=io.StringIO(newline="")
    writer=csv.writer(buf,lineterminator="\n")
    writer.writerow(["id","gold","original_v9","batch_v9"])
    writer.writerows((uid,gold[uid],original[uid],batch[uid]) for uid in batch)
    c.atom(REPORT/"comparison.csv",buf.getvalue().encode())
    for job in jobs:
        for raw in (BASE/"raw"/job["tag"]).glob("*"):
            c.atom(REPORT/job["remote_id"]/raw.name,raw.read_bytes())
    print(f"Paired validation: {len(gold)-len(changes)}/100 decisions match; {improved} corrected, "
          f"{len(changes)-improved} new errors. Useful F1 {before:.4f} -> {after:.4f}.")


def main():
    from openai import OpenAI
    from credential import keychain
    os.umask(0o077)
    master=c.db_open()
    c.prepare(master)
    with (c.DATA/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db=c.db_open(BASE)
        prepare_validation(db)
        # Reserve all possible validation attempts inside the SAME authorized project budget.
        reserve=db.execute("SELECT SUM(ceiling) FROM reviews").fetchone()[0]*c.MAX_TRIES
        with master:
            upper,_,reserved=c.money(master)
            available=c.CAP-upper-reserved+int(c.setting(master,"validation_reserve",0))
            if reserve>available:
                raise ValueError("Insufficient remaining budget to reserve the validation comparison.")
            c.put(master,"validation_reserve",reserve)
            c.put(master,"status","Corpus admission paused for matched Batch validation")
            c.event(master,"Checking Batch on the same 100 frozen V9 validation reviews.")
        client=OpenAI(api_key=os.environ.get("OPENAI_CORPUS_API_KEY") or keychain(),base_url="https://api.openai.com/v1",
                      max_retries=0,timeout=90)
        # Collect already accepted corpus jobs while validation runs, never submit additional corpus requests here.
        def collect_corpus():
            for job in master.execute("SELECT * FROM jobs WHERE state='remote'").fetchall():
                c.poll(master,c.DATA,client,job)
            with master:
                c.put(master,"heartbeat",c.now())
        rc=c.operate(db,BASE,client,delay=30,on_poll=collect_corpus)
        if rc:
            return rc
        score(db)
        upper,est,pending=c.money(db)
        if pending: raise ValueError("Unsettled validation jobs.")
        with master:
            c.put(master,"validation_upper",upper)
            c.put(master,"validation_estimate",est)
            c.put(master,"validation_reserve",0)
            c.event(master,"Validation comparison saved; ready to review before resuming corpus admission.")
    return 0


if __name__=="__main__":
    sys.exit(main())
