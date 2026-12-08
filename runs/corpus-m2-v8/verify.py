"""Verify the shared V8 study files or audit the coordinator’s raw Batch journal."""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
import sqlite3
import sys

import corpus as c

HERE = c.HERE
ROOT = c.ROOT
FINAL = ROOT / "results/corpus-m2-v8"
REPORT = HERE / "validation-batch"
sys.path.insert(0, str(ROOT))
from evaluate import score


def records(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def verify_batch_validation():
    reference = {r["id"]: int(r["final_code"]) for r in records(ROOT/"results/m2/validation.csv")}
    synchronous = {r["id"]: r for r in records(ROOT/"runs/experiment-4/versions/v08/validation/predictions.csv")}
    paired = records(REPORT/"comparison.csv")
    expected = json.loads((REPORT/"metrics.json").read_bytes())
    sync, batch = {}, {}
    confidence_matches = 0
    for row in paired:
        uid = row["id"]
        original = synchronous[uid]
        assert uid not in sync and int(row["gold"]) == reference[uid]
        assert row["sync_label"] == original["prediction"] and row["sync_confidence"] == original["confidence"]
        assert row["response_id"] and row["response_id"] != original["response_id"]
        assert row["batch_label"] in ("0", "1") and 0 <= int(row["batch_confidence"]) <= 20
        sync[uid], batch[uid] = int(row["sync_label"]), int(row["batch_label"])
        confidence_matches += row["sync_confidence"] == row["batch_confidence"]
    assert len(paired) == 100 and sync.keys() == reference.keys() == synchronous.keys()
    assert expected["original"] == score(reference, sync) and expected["batch"] == score(reference, batch)
    assert expected["label_agreement"] == sum(sync[uid] == batch[uid] for uid in reference)
    assert expected["confidence_agreement"] == confidence_matches


def published_results():
    sample = [r["review_id"] for r in records(HERE / "test-ids.csv")]
    texts = {r["review_id"]: r["review_text"] for r in records(HERE / "test-reviews.csv")}
    assert len(texts) == len(sample) == 100 and list(texts) == sample
    gold = set()
    for name, fingerprint in c.GOLDS.items():
        assert c.sha((ROOT/name).read_bytes()) == fingerprint
        gold.update(r["id"] for r in records(ROOT/name))
    assert len(gold)==200
    c.archived_request()
    digest = hashlib.sha256()
    corpus = {}
    reference_texts, reference_authors = set(), set()
    with gzip.open(c.FRAME,"rb") as data:
        for line in data:
            digest.update(line)
            row=json.loads(line)
            if row["id"] in texts:
                assert texts[row["id"]] == row["text"]
            if row["id"] in gold:
                reference_texts.add(row["text_group"])
                reference_authors.add(row["author_group"])
            else:
                assert row["id"] not in corpus
                corpus[row["id"]]=(row["text_group"],row["author_group"])
    assert digest.hexdigest()==c.FRAME_HASH and len(corpus)==118663

    totals=Counter()
    distribution=Counter()
    labels={}
    resp=set()
    with (FINAL/"labels.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            uid=row["review_id"]
            assert uid in corpus and uid not in labels and row["response_id"] and row["response_id"] not in resp
            assert row["status"]=="valid" and not row["error"] and row["label_source"]=="model" and row["prompt"]==c.PROFILE
            label,confidence=int(row["label"]),int(row["confidence"])
            assert label in (0, 1) and 0 <= confidence <= 20
            labels[uid] = (label, confidence, row["response_id"])
            resp.add(row["response_id"])
            totals[label]+=1
            distribution[confidence]+=1
    assert labels.keys() == corpus.keys() and len(resp) == len(corpus)
    assert sample == sorted(labels,key=lambda uid:c.sha(("M2-test-100-20261202|"+uid).encode()))[:100]
    config = json.loads((HERE / "config.json").read_bytes())
    published = dict(prompt=c.PROFILE, prompt_sha256=config["prompt_sha256"], config_sha256=c.CFG_HASH,
                     corpus_sha256=c.FRAME_HASH, labels_sha256=c.sha((FINAL/"labels.csv").read_bytes()),
                     target=len(corpus), valid=len(labels), unique_response_ids=len(resp), useful=totals[1],
                     not_useful=totals[0], confidence_counts={str(i):distribution[i] for i in sorted(distribution)},
                     test_sample_size=len(sample), test_ids_sha256=c.sha((HERE/"test-ids.csv").read_bytes()),
                     test_ids_with_reference_text=sum(corpus[uid][0] in reference_texts for uid in sample),
                     test_ids_with_reference_author=sum(corpus[uid][1] in reference_authors for uid in sample),
                     distinct_test_text_groups=len({corpus[uid][0] for uid in sample}))
    return published, labels


def audit_journal(published, labels):
    db=sqlite3.connect(f"file:{c.DATA/'progress.sqlite3'}?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    assert c.setting(db,"status")=="Complete" and c.setting(db,"config")==c.CFG_HASH
    assert c.setting(db,"validation_ok")==c.CFG_HASH
    jobs=list(db.execute("SELECT * FROM jobs ORDER BY id"))
    assert all(j["state"]=="done" for j in jobs)
    assert db.execute("SELECT count(*) FROM jobs WHERE remote_id IS NOT NULL").fetchone()[0]==len({j["remote_id"] for j in jobs if j["remote_id"]})
    raw={}
    status_counts=Counter()
    for job in jobs:
        directory=c.DATA/"raw"/job["tag"]
        if job["remote_id"]:
            metadata=json.loads((directory/"batch.json").read_bytes())
            assert metadata["id"]==job["remote_id"] and metadata["metadata"]["run"]==c.setting(db,"run")
            assert metadata["metadata"]["job"]==job["tag"]
        for path in (directory/"output.jsonl",directory/"errors.jsonl"):
            if not path.is_file():
                continue
            with path.open() as rows:
                for line in rows:
                    envelope=json.loads(line)
                    label,confidence,reason,body=c.decode_record(envelope)
                    if reason is None:
                        uid=envelope["custom_id"]
                        assert uid in labels and uid not in raw
                        raw[uid]=(label,confidence,body["id"])
        status_counts[job["remote_status"]]+=1

    assert raw == labels
    assert (FINAL/"labels.csv").read_bytes()==(c.DATA/"labels.csv").read_bytes()
    upper,estimate,reserved=c.money(db)
    assert upper+reserved<=c.CAP and reserved==0
    check=json.loads((REPORT/"metrics.json").read_bytes())
    metrics=dict(**published, estimated_total_usd=estimate/c.DOLLAR,conservative_total_usd=upper/c.DOLLAR,
                 estimated_validation_usd=check["cost_usd"],cap_usd=c.CAP/c.DOLLAR,batch_states=status_counts,
                 first_event_utc=db.execute("SELECT min(at) FROM events").fetchone()[0],
                 last_event_utc=db.execute("SELECT max(at) FROM events").fetchone()[0],
                 attempts=dict(db.execute("SELECT tries,count(*) FROM reviews GROUP BY tries")))
    db.close()
    # Preserve the original serialized release when the recomputed values match.
    path = FINAL / "run-summary.json"
    if path.exists():
        assert json.loads(json.dumps(metrics)) == json.loads(path.read_bytes())
    else:
        c.atom(path, json.dumps(metrics,indent=2).encode()+b"\n")
    print(json.dumps(metrics,indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--published", action="store_true", help="Check the files in a fresh clone.")
    args = parser.parse_args()
    verify_batch_validation()
    published, labels = published_results()
    if args.published:
        summary = json.loads((FINAL/"run-summary.json").read_bytes())
        assert published == {key:summary[key] for key in published}
        print(f"Verified paired Batch validation, {len(labels):,} production labels and all {published['test_sample_size']} test reviews.")
    else:
        audit_journal(published, labels)
