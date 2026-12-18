"""Separate durable production batch journal. No API requests without the explicit run action."""

import argparse
import csv
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import uuid
from human_data import ANNOTATION, ROOT, OUT, human_rows, allocate

sys.path.insert(0, str(ANNOTATION / "runs/corpus-m2-v8"))
import corpus as worker

JOURNAL = ROOT / ".local/retained-corpus"
PUBLIC = ROOT / "outputs/10_corpus"
SETTINGS = PUBLIC / "config.json"
PRICE_LIMIT = 197.80  # Retain $2.20 of the $200 ceiling for the separate 100-post pilot.
N = 118563
PILOT = 100
worker.CAP = round(PRICE_LIMIT * worker.DOLLAR)
worker.DATA = JOURNAL
worker.ARCHIVE = PUBLIC
worker.ROOT = ROOT
worker.PROFILE = "retained-m2"
original_job = worker.new_job


def freeze():
    prompt_dir = ROOT / "outputs/09_search"
    selection = json.loads((prompt_dir / "selection.json").read_bytes())
    trajectory = list(csv.DictReader((prompt_dir / "trajectory.csv").open()))
    locked = selection["selected"]
    assert len(trajectory) == 6 and trajectory[0]["incumbent"] == "r0"
    assert max(trajectory, key=lambda r: float(r["validation"]))["incumbent"] == locked
    assert all(
        float(a["development"]) <= float(b["development"])
        for a, b in zip(trajectory, trajectory[1:])
    )
    assert (prompt_dir / "evaluation.json").exists()
    assert locked in {"r0", *[f"r{i}{c}" for i in range(1, 6) for c in "ab"]}
    path = prompt_dir / locked / "prompt.txt"
    assert worker.sha(path.read_bytes()) == selection["prompt_sha256"]
    protocol = prompt_dir / "protocol.json"
    plan = json.loads(protocol.read_bytes())
    assert path.read_text().startswith(plan["start"])
    config = plan["classifier"]["request"]
    worker.PROFILE = "retained-m2-" + locked
    assert config["model"] == "gpt-6.2-sol" and config["store"] is False and not config["tools"]
    assert config["max_output_tokens"] == 1024 and config["reasoning"]["effort"] == "low"
    assert config["text"]["format"]["schema"]["properties"]["confidence"]["enum"] == list(range(21))
    manifest = ROOT / "outputs/08_stratified/reference.csv"
    assert len(set(r["review_id"] for r in csv.DictReader(manifest.open()))) == 300
    cfg = dict(
        study=worker.PROFILE,
        prompt_path=path.relative_to(ROOT).as_posix(),
        prompt_sha256=worker.sha(path.read_bytes()),
        request=config,
        frame_sha256=worker.FRAME_HASH,
        excluded_human_reviews=300,
        folds_sha256=worker.sha(manifest.read_bytes()),
        target=N,
        cap_usd=PRICE_LIMIT,
        method="Batch API, one sanitized review per request, no human labels",
        pilot=PILOT,
        order="SHA-256 of retained-corpus| followed by review ID",
    )
    content = json.dumps(cfg, indent=2, ensure_ascii=False).encode() + b"\n"
    if SETTINGS.exists():
        assert SETTINGS.read_bytes() == content
    else:
        worker.atom(SETTINGS, content)
    worker.CFG_HASH = worker.sha(content)


def prepare(db):
    request = worker.archived_request()
    if worker.setting(db, "config"):
        assert worker.setting(db, "config") == worker.CFG_HASH
        assert int(worker.setting(db, "cap")) == worker.CAP
        assert db.execute("select count(*) from reviews").fetchone()[0] == N
        return
    reference = human_rows()
    gold = {r["review_id"]: r["text"] for r in reference}
    assert len(gold) == 300 and len(allocate(reference)) == 300
    hasher = hashlib.sha256()
    data = {}
    with gzip.open(worker.FRAME, "rb") as lines:
        for line in lines:
            hasher.update(line)
            r = json.loads(line)
            k = r["id"]
            assert k not in data
            data[k] = r["text"]
    assert hasher.hexdigest() == worker.FRAME_HASH
    assert len(data) == 118863 and all(data[k] == text for k, text in gold.items())
    ids = sorted(
        set(data) - set(gold),
        key=lambda k: hashlib.sha256(("retained-corpus|" + k).encode()).digest(),
    )
    assert len(ids) == N and not set(ids) & set(gold)
    with db:
        for k in ids:
            b = len(worker.encoded({**request, "input": data[k]})) + 2048
            if b >= 272000:
                raise ValueError("Outside short-context price tier")
            ceiling = b * worker.INPUT_UPPER + request["max_output_tokens"] * worker.OUTPUT
            db.execute("insert into reviews(id,text,ceiling) values(?,?,?)", (k, data[k], ceiling))
        for k, v in dict(
            config=worker.CFG_HASH,
            cap=worker.CAP,
            run=uuid.uuid4().hex,
            pilot=PILOT,
            chunk=240,
            slots=42,
        ).items():
            worker.put(db, k, v)
        worker.event(db, "Frozen 118,563 inputs excluding all 300 human-coded IDs.")


def guarded_job(db):
    if not worker.setting(db, "pilot_ok"):
        pilot = db.execute(
            "SELECT * FROM jobs WHERE state='done' AND remote_status='completed' ORDER BY id LIMIT 1"
        ).fetchone()
        if pilot:
            rows = worker.members(db, pilot["id"])
            if len(rows) != PILOT or any(r["state"] != "valid" for r in rows):
                raise ValueError("Review the pilot response integrity before scaling")
            estimate = pilot["estimate"] * N / (PILOT * worker.DOLLAR)
            if estimate > PRICE_LIMIT or not (
                0 < pilot["estimate"] <= pilot["upper_cost"] <= pilot["ceiling"]
            ):
                raise ValueError(
                    f"Pilot price check requires review. Projection {estimate:.2f} USD"
                )
            with db:
                worker.put(db, "pilot_ok", worker.CFG_HASH)
                worker.put(db, "pilot_projection", estimate)
                worker.event(
                    db,
                    f"Pilot valid for all {PILOT}. Token-based projected total USD {estimate:.2f}.",
                )
    return original_job(db)


def finish(db):
    assert worker.setting(db, "status") == "Complete"
    assert (
        db.execute(
            "SELECT COUNT(DISTINCT response_id) FROM reviews WHERE state='valid' AND label IN (0,1) AND confidence BETWEEN 0 AND 20"
        ).fetchone()[0]
        == N
    )
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["review_id", "label", "confidence"])
    writer.writerows(db.execute("SELECT id,label,confidence FROM reviews ORDER BY id"))
    worker.atom(PUBLIC / "labels.csv", output.getvalue().encode())
    upper, cost, reserve = worker.money(db)
    assert 0 < cost <= upper <= worker.CAP and reserve == 0
    info = dict(
        config_sha256=worker.CFG_HASH,
        labels_sha256=worker.sha(output.getvalue().encode()),
        target=N,
        valid=N,
        distinct_responses=N,
        useful=db.execute("SELECT SUM(label) FROM reviews").fetchone()[0],
        estimated_usd=cost / worker.DOLLAR,
        upper_usd=upper / worker.DOLLAR,
        cap_usd=PRICE_LIMIT,
        completed_batches=db.execute(
            "SELECT COUNT(*) FROM jobs WHERE remote_status='completed'"
        ).fetchone()[0],
    )
    worker.atom(PUBLIC / "summary.json", json.dumps(info, indent=2).encode() + b"\n")
    print(info)


def main(action):
    os.umask(0o077)
    if action == "status":
        import sqlite3

        conn = sqlite3.connect((JOURNAL / "progress.sqlite3").as_uri() + "?mode=ro", uri=True)
        print(worker.summary(conn))
        for r in conn.execute("SELECT detail FROM events WHERE detail LIKE 'Pilot%'"):
            print(r[0])
        return 0
    freeze()
    JOURNAL.mkdir(exist_ok=True, parents=True)
    with (JOURNAL / "worker.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        db = worker.db_open(JOURNAL)
        prepare(db)
        if action == "prepare":
            print(worker.summary(db))
            return 0
        if action == "run" and worker.setting(db, "status") != "Complete":
            assert not worker.setting(db, "operator_hold")
            from openai import OpenAI
            from credential import keychain

            key = os.getenv("OPENAI_CORPUS_API_KEY") or os.getenv("OPENAI_API_KEY") or keychain()
            client = OpenAI(
                api_key=key,
                base_url="https://api.openai.com/v1",
                max_retries=0,
                timeout=150,
                default_headers={"Accept-Encoding": "identity"},
            )
            # A file POST may have succeeded even if the local decoder failed.
            # Reuse only the upload carrying this journal's unique job tag.
            for job in db.execute(
                "SELECT * FROM jobs WHERE state='prepared' AND file_id IS NULL"
            ).fetchall():
                filename = f"{worker.PROFILE}-{job['tag']}.jsonl"
                files = client.files.list(purpose="batch", limit=50).data
                matches = [f for f in files if f.filename == filename]
                if matches:
                    assert len(matches) == 1 and matches[0].bytes == len(
                        worker.content(db, job["id"])
                    )
                    with db:
                        db.execute(
                            "UPDATE jobs SET file_id=? WHERE id=?", (matches[0].id, job["id"])
                        )
                        worker.event(db, "Matched the pending input upload to the frozen job.")
            worker.new_job = guarded_job
            code = worker.operate(db, JOURNAL, client, delay=60)
            if code:
                return code
        finish(db)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["prepare", "run", "status", "export"])
    raise SystemExit(main(ap.parse_args().action))
