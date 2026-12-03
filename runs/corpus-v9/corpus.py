"""Resume the frozen V9 corpus run. Amounts in the journal are integer nanodollars."""
import argparse
import csv
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / ".local/corpus-v9"
ARCHIVE = ROOT / "runs/validation/validation-sol-6.2-v9"
FRAME = ROOT / "data/starfield.clean.jsonl.gz"
CFG_HASH = "d12f03ae633041f8dc148e446d0428117f7e6b52a3e9f1c5f00e108f737e7f1f"
FRAME_HASH = "748357dd3db645030c4d2347fae95a363b2585a35a509729761a73395c3d7683"
GOLDS = {"results/gold/final-codes.csv": "cbba7edaa083334a8843f1a3330120e20af9988f837d354586d6f95eb6771891",
         "runs/validation/gold.csv": "b13b7df8aa1a02411967f9e00c1c41f5ff84b3a03682a242f287223ad21ed669"}
PROFILE = "v9"
WITH_CONFIDENCE = False
MODEL = "gpt-6.2-sol"
DOLLAR = 1_000_000_000
CAP = 340 * DOLLAR
# Batch USD per million tokens: input 1, upper input tier (12h cache write) 2.50, output 5.
INPUT, INPUT_UPPER, OUTPUT = 1000, 2500, 5000
TERMINAL = {"completed", "expired", "cancelled", "failed"}
RETRYABLE = {"batch_expired", "request_timeout", "rate_limit_exceeded", "server_error", "batch_cancelled"}
QUEUE_LIMIT = {"token_limit_exceeded", "enqueued_token_limit_exceeded", "rate_limit_exceeded"}
MAX_TRIES = 3


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archived_request():
    config = (ARCHIVE / "config.json").read_bytes()
    cfg = json.loads(config)
    prompt_path = ROOT / cfg["prompt_path"] if "prompt_path" in cfg else ARCHIVE / "prompt.txt"
    prompt = prompt_path.read_bytes()
    if sha(config) != CFG_HASH or sha(prompt) != cfg["prompt_sha256"]:
        raise ValueError(f"Archived {PROFILE} configuration or prompt has changed.")
    return {**cfg["request"], "instructions": prompt.decode()}


def atom(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def db_open(base=None):
    base = DATA if base is None else base
    base.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(base / "progress.sqlite3", timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reviews(seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, text TEXT NOT NULL,
          ceiling INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'ready', tries INTEGER NOT NULL DEFAULT 0,
          label INTEGER CHECK(label IN (0,1)), reason TEXT, response_id TEXT UNIQUE);
        CREATE INDEX IF NOT EXISTS review_queue ON reviews(state,seq);
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, tag TEXT UNIQUE NOT NULL, state TEXT NOT NULL,
          file_id TEXT, remote_id TEXT UNIQUE, remote_status TEXT, successes INTEGER DEFAULT 0, failures INTEGER DEFAULT 0,
          ceiling INTEGER NOT NULL, upper_cost INTEGER DEFAULT 0, estimate INTEGER DEFAULT 0, touched TEXT);
        CREATE TABLE IF NOT EXISTS members(job INTEGER REFERENCES jobs(id), review INTEGER REFERENCES reviews(seq),
          PRIMARY KEY(job,review));
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at TEXT, detail TEXT);
    """)
    if WITH_CONFIDENCE and "confidence" not in {r[1] for r in db.execute("PRAGMA table_info(reviews)")}:
        db.execute("ALTER TABLE reviews ADD COLUMN confidence INTEGER CHECK(confidence BETWEEN 0 AND 20)")
    return db


def setting(db, k, default=None):
    row = db.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
    return row[0] if row else default


def put(db, k, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(value)))


def event(db, detail):
    db.execute("INSERT INTO events(at,detail) VALUES(?,?)", (now(), detail))
    print(now(), detail, flush=True)


def prepare(db):
    request = archived_request()
    if setting(db, "config"):
        if setting(db, "config") != CFG_HASH or int(setting(db, "cap")) != CAP:
            raise ValueError("Journal does not match this budget and protocol.")
        return
    gold = set()
    for path, expected in GOLDS.items():
        src = ROOT / path
        if sha(src.read_bytes()) != expected:
            raise ValueError(f"Gold file changed: {path}")
        with src.open() as handle:
            gold.update(r["id"] for r in csv.DictReader(handle))
    frame_hash = hashlib.sha256()
    seen = set()
    with db, gzip.open(FRAME, "rb") as lines:
        for line in lines:
            frame_hash.update(line)
            row = json.loads(line)
            if row["id"] in seen:
                raise ValueError("Repeated frame ID.")
            seen.add(row["id"])
            if row["id"] in gold:
                continue
            body_bytes = len(encoded({**request, "input": row["text"]}))
            # UTF-8 byte bound plus interface/schema framing overhead, checked against actual usage at ingestion.
            input_bound = body_bytes + 2048
            if input_bound >= 272000:
                raise ValueError("Long-context pricing requires separate accounting.")
            ceiling = input_bound * INPUT_UPPER + request["max_output_tokens"] * OUTPUT
            db.execute("INSERT INTO reviews(id,text,ceiling) VALUES(?,?,?)", (row["id"], row["text"], ceiling))
        if frame_hash.hexdigest() != FRAME_HASH or len(seen) != 118863 or len(gold) != 200 or not gold <= seen:
            raise ValueError("Frame or reference set mismatch.")
        put(db, "config", CFG_HASH)
        put(db, "cap", CAP)
        put(db, "run", uuid.uuid4().hex)
        put(db, "chunk", 500)
        event(db, "Prepared 118,663 unique reviews; excluded the 200 human-coded IDs.")


def money(db):
    sql = """SELECT COALESCE(SUM(upper_cost),0), COALESCE(SUM(estimate),0),
        COALESCE(SUM(CASE WHEN state!='done' THEN ceiling ELSE 0 END),0) FROM jobs"""
    upper, estimate, reserved = db.execute(sql).fetchone()
    return upper + int(setting(db,"validation_upper",0)), estimate + int(setting(db,"validation_estimate",0)), reserved + int(setting(db,"validation_reserve",0))


def new_job(db):
    upper, _, reserved = money(db)
    available = CAP - upper - reserved
    size = int(setting(db, "chunk", "500"))
    if not db.execute("SELECT 1 FROM reviews WHERE state='valid' LIMIT 1").fetchone():
        if db.execute("SELECT 1 FROM jobs WHERE state!='done'").fetchone():
            return None
        size = min(size, int(setting(db,"pilot",25)))
    rows = db.execute("SELECT seq,ceiling FROM reviews WHERE state='ready' ORDER BY seq LIMIT ?", (size,)).fetchall()
    members, reserve = [], 0
    for r in rows:
        if reserve + r["ceiling"] > available:
            break
        members.append(r["seq"])
        reserve += r["ceiling"]
    if not members:
        return None
    with db:
        cur = db.execute("INSERT INTO jobs(tag,state,ceiling,touched) VALUES(?,'prepared',?,?)",
                         (uuid.uuid4().hex, reserve, now()))
        jid = cur.lastrowid
        db.executemany("INSERT INTO members VALUES(?,?)", [(jid, seq) for seq in members])
        db.executemany("UPDATE reviews SET state='assigned' WHERE seq=?", [(seq,) for seq in members])
    return jid


def members(db, jid):
    return db.execute("SELECT r.* FROM reviews r JOIN members m ON r.seq=m.review WHERE m.job=? ORDER BY r.seq",
                      (jid,)).fetchall()


def content(db, jid):
    request = archived_request()
    return b"".join(encoded({"custom_id": r["id"], "method": "POST", "url": "/v1/responses",
                             "body": {**request, "input": r["text"]}}) + b"\n" for r in members(db, jid))


def bind(db, job, remote):
    if remote.input_file_id != job["file_id"] or (remote.metadata or {}).get("job") != job["tag"] or (remote.metadata or {}).get("run") != setting(db, "run"):
        raise ValueError("Provider batch identity mismatch.")
    with db:
        db.execute("UPDATE jobs SET state='remote', remote_id=?,remote_status=?,touched=? WHERE id=?",
                   (remote.id, remote.status, now(), job["id"]))
        event(db, f"Batch {job['id']} acknowledged as {remote.id}.")


def submit(db, client, job):
    if not job["file_id"]:
        name = f"{PROFILE}-{job['tag']}.jsonl"
        uploaded = client.files.create(purpose="batch", file=(name, content(db, job["id"]), "application/jsonl"))
        with db:
            db.execute("UPDATE jobs SET file_id=? WHERE id=?", (uploaded.id, job["id"]))
        job = db.execute("SELECT * FROM jobs WHERE id=?", (job["id"],)).fetchone()
    with db:
        db.execute("UPDATE jobs SET state='creating',touched=? WHERE id=?", (now(), job["id"]))
    # Disable all SDK retries. Once this POST might have reached the provider, reconcile by tag before doing anything else.
    import openai
    import httpx
    try:
        remote = client.batches.create(input_file_id=job["file_id"], endpoint="/v1/responses", completion_window="24h",
                                       metadata={"run": setting(db, "run"), "job": job["tag"]})
    except openai.APIError as exc:
        status = getattr(exc, "status_code", None)
        before_send = isinstance(exc.__cause__, (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout))
        if before_send or (status is not None and 400 <= status < 500 and status not in (408,409)):
            with db:
                db.execute("UPDATE jobs SET state='prepared' WHERE id=?", (job["id"],))
        if status in (400, 429) and getattr(exc, "code", None) in QUEUE_LIMIT:
            with db:
                db.execute("UPDATE reviews SET state='ready' WHERE seq IN (SELECT review FROM members WHERE job=?)", (job["id"],))
                db.execute("UPDATE jobs SET state='done',remote_status='capacity_rejected',touched=? WHERE id=?", (now(),job["id"]))
                throttle(db, len(members(db, job["id"])))
                event(db, f"Provider queue full for batch {job['id']}; backed off without billing.")
            return
        raise
    bind(db, job, remote)


def recover(db, client, job):
    matches = [b for b in client.batches.list(limit=100) if (b.metadata or {}).get("job") == job["tag"]
               and (b.metadata or {}).get("run") == setting(db, "run")]
    if len(matches) > 1:
        raise ValueError("Multiple provider batches for one intent. Inspect before continuing.")
    if matches:
        bind(db, job, matches[0])


def decode_record(record):
    outer = record.get("response") or {}
    body = outer.get("body") or {}
    err = record.get("error") or body.get("error") or {}
    if isinstance(err, dict) and err.get("code"):
        return None, None, str(err["code"]), body
    if outer.get("status_code") != 200:
        return None, None, "http_" + str(outer.get("status_code")), body
    model = body.get("model") or ""
    if model != MODEL and not model.startswith(MODEL+"-"):
        raise ValueError("Unexpected provider model. Audit the raw result.")
    parts = [p for m in body.get("output", []) if m.get("type") == "message" for p in m.get("content", [])]
    text = "".join(p.get("text","") for p in parts if p.get("type") == "output_text")
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    if (body.get("status") == "completed" and not any(p.get("type") == "refusal" for p in parts)
            and isinstance(obj,dict) and set(obj) == ({"label","confidence"} if WITH_CONFIDENCE else {"label"}) and type(obj["label"]) is int
            and obj["label"] in (0,1) and body.get("id")):
        confidence = obj.get("confidence")
        if WITH_CONFIDENCE and (type(confidence) is not int or not 0 <= confidence <= 20):
            return None, None, "invalid_confidence", body
        return obj["label"], confidence, None, body
    return None, None, "invalid_output", body


def throttle(db, size):
    if time.time() >= float(setting(db, "cooldown", 0)):
        slots = int(setting(db, "slots", 8))
        if slots > 1:
            put(db, "slots", max(1, slots // 2))
        elif size > 1:
            put(db, "chunk", max(1, min(int(setting(db, "chunk")), size) // 2))
    put(db, "cooldown", time.time() + 120)


def settle(db, job, remote, files):
    assigned = {r["id"]: r for r in members(db, job["id"])}
    outcomes = {}
    for path in files:
        for line in path.read_bytes().splitlines():
            rec = json.loads(line)
            uid = rec["custom_id"]
            if uid not in assigned or uid in outcomes:
                raise ValueError("Duplicate or foreign output ID. Audit the saved files.")
            outcomes[uid] = decode_record(rec)
    errors = getattr(remote.errors, "data", None) or []
    codes = {str(e.code) for e in errors}
    capacity = remote.status == "failed" and bool(codes & QUEUE_LIMIT) and not outcomes
    if remote.status == "failed" and not capacity:
        raise ValueError(f"Provider rejected batch {job['id']}: {sorted(codes)}. Raw batch status saved.")
    if remote.status == "completed" and set(outcomes) != set(assigned):
        raise ValueError("Provider marked batch complete with missing IDs. Reservations retained.")
    upper = estimate = 0
    with db:
        for uid,r in assigned.items():
            label, confidence, why, body = outcomes.get(uid, (None, None, "queue_capacity" if capacity else "missing_" + remote.status, {}))
            usage = body.get("usage") or {}
            if all(type(usage.get(k)) is int and usage[k]>=0 for k in ("input_tokens","output_tokens")):
                inp,out = usage["input_tokens"],usage["output_tokens"]
                billed = inp * INPUT_UPPER + out * OUTPUT
                ordinary = inp * INPUT + out * OUTPUT
                if WITH_CONFIDENCE:
                    details = usage.get("input_tokens_details") or {}
                    writes = details.get("cache_write_tokens_details") or {}
                    cached = details.get("cached_tokens", 0)
                    short, long = writes.get("ttl_30m_tokens", 0), writes.get("ttl_12h_tokens", 0)
                    if any(type(v) is not int or v < 0 for v in (cached,short,long)) or cached+short+long > inp:
                        raise ValueError("Inconsistent token usage details.")
                    ordinary += -950*cached + 250*short + 1500*long
                    if details.get("cache_write_tokens") == short+long:
                        billed = ordinary
                estimate += ordinary
            elif capacity or (why == "batch_expired" and not body):
                billed = 0
            else:
                # An unknown bill keeps its full reservation, including for invalid or missing responses.
                billed = r["ceiling"]
                estimate += billed
            if billed > r["ceiling"]:
                raise ValueError("Observed usage exceeds cost reservation. Reconcile billing before continuing.")
            upper += billed
            tries = r["tries"] + (0 if capacity else 1)
            retry = why in RETRYABLE or why in ("queue_capacity","missing_expired","missing_cancelled","http_429","http_500","http_502","http_503","http_504")
            state = "valid" if label is not None else "ready" if retry and tries < MAX_TRIES else "error"
            db.execute("UPDATE reviews SET state=?,tries=?,label=?,reason=?,response_id=? WHERE seq=?",
                       (state,tries,label,why,body.get("id") if label is not None else None,r["seq"]))
            if WITH_CONFIDENCE:
                db.execute("UPDATE reviews SET confidence=? WHERE seq=?", (confidence,r["seq"]))
        if capacity:
            throttle(db, len(assigned))
        db.execute("UPDATE jobs SET state='done',upper_cost=?,estimate=?,touched=? WHERE id=?",
                   (upper,estimate,now(),job["id"]))
        event(db, f"Batch {job['id']} archived ({remote.status}); {sum(x[0] is not None for x in outcomes.values())} valid labels saved.")


def poll(db, base, client, job):
    remote = client.batches.retrieve(job["remote_id"])
    counts = remote.request_counts
    with db:
        db.execute("UPDATE jobs SET remote_status=?,successes=?,failures=?,touched=? WHERE id=?",
                   (remote.status,counts.completed if counts else 0,counts.failed if counts else 0,now(),job["id"]))
    if remote.status not in TERMINAL:
        return
    directory = base / "raw" / job["tag"]
    atom(directory/"batch.json", remote.model_dump_json().encode())
    paths = []
    for kind, fid in (("output",remote.output_file_id),("errors",remote.error_file_id)):
        if fid:
            path = directory / (kind+".jsonl")
            if not path.exists():
                atom(path,client.files.content(fid).read())
            paths.append(path)
    settle(db, job, remote, paths)


def summary(db):
    states = dict(db.execute("SELECT state,count(*) FROM reviews GROUP BY state"))
    total = sum(states.values())
    valid, error = states.get("valid",0), states.get("error",0)
    upper, estimate, reserved = money(db)
    remote = db.execute("SELECT COUNT(*),COALESCE(SUM(successes),0),COALESCE(SUM(failures),0) FROM jobs WHERE state='remote'").fetchone()
    uncertain = db.execute("SELECT COUNT(*) FROM jobs WHERE state='creating'").fetchone()[0]
    return (f"{valid:,}/{total:,} labels saved ({100*valid/max(total,1):.1f}%) | {error:,} need review | "
            f"{states.get('ready',0):,} waiting | {states.get('assigned',0):,} assigned\n"
            f"{remote[0]} active batches | provider reports {remote[1]:,} complete + {remote[2]:,} failed in active batches | "
            f"{uncertain} awaiting submission confirmation\n"
            f"Estimated settled ${estimate/DOLLAR:.2f} | conservative settled ${upper/DOLLAR:.2f} + "
            f"reserved ${reserved/DOLLAR:.2f} / ${CAP/DOLLAR:.2f} | {setting(db,'status','Ready')}")


def export(db, base):
    path = base / "labels.csv"
    with tempfile.NamedTemporaryFile(mode="w", dir=base, prefix=".labels-", delete=False, newline="") as stream:
        tmp = Path(stream.name)
        out = csv.writer(stream)
        extra = ["confidence"] if WITH_CONFIDENCE else []
        out.writerow(["review_id","label",*extra,"label_source","prompt","response_id","status","error"])
        fields = ",".join(["id","label",*extra,"response_id","state","reason"])
        for row in db.execute(f"SELECT {fields} FROM reviews ORDER BY seq"):
            out.writerow([row["id"],row["label"],*(row[k] for k in extra),"model",PROFILE,
                          row["response_id"],row["state"],row["reason"]])
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp,path)
    return path


def operate(db, base, client, delay=45, on_poll=None):
    import openai
    failures = 0
    while True:
        try:
            if on_poll:
                on_poll()
            for job in db.execute("SELECT * FROM jobs WHERE state='remote' ORDER BY id").fetchall():
                poll(db,base,client,job)
            for job in db.execute("SELECT * FROM jobs WHERE state='creating' ORDER BY id").fetchall():
                recover(db,client,job)
            unresolved = db.execute("SELECT 1 FROM jobs WHERE state='creating' LIMIT 1").fetchone()
            if not unresolved and time.time() >= float(setting(db,"cooldown",0)):
                for job in db.execute("SELECT * FROM jobs WHERE state='prepared' ORDER BY id").fetchall():
                    submit(db,client,job)
                while (time.time() >= float(setting(db, "cooldown", 0)) and
                       db.execute("SELECT COUNT(*) FROM jobs WHERE state!='done'").fetchone()[0] < int(setting(db, "slots", 8))):
                    jid = new_job(db)
                    if jid is None:
                        break
                    submit(db,client,db.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone())
            live = db.execute("SELECT COUNT(*) FROM jobs WHERE state!='done'").fetchone()[0]
            waiting = db.execute("SELECT COUNT(*) FROM reviews WHERE state='ready'").fetchone()[0]
            if not live and not waiting:
                count = db.execute("SELECT COUNT(*) FROM reviews WHERE state='error'").fetchone()[0]
                message = f"Finished with {count} unresolved IDs" if count else "Complete"
                export(db,base)
                with db:
                    put(db,"status",message)
                    event(db,message)
                print(summary(db), flush=True)
                return 2 if count else 0
            cooling = time.time() < float(setting(db,"cooldown",0))
            if not live and not cooling and waiting:
                raise ValueError("Budget guard paused new submissions. Saved results are available via export.")
            message = "Recovering submission by provider metadata" if unresolved else "Waiting for queue capacity" if cooling else "Running"
            failures = 0
            wait = delay
        except openai.APIError as exc:
            status = getattr(exc,"status_code",None)
            code = getattr(exc,"code",None)
            if status in (401,403,404) or code in {"insufficient_quota","billing_hard_limit_reached"}:
                raise ValueError(f"Provider access error ({status}, {code}); check the corpus key/project and resume.") from None
            if status is not None and status < 500 and status not in (408,409,429):
                raise ValueError(f"Provider request failed ({status}, {code}). Check the project before resuming.") from None
            failures += 1
            wait = min(300, 5 * 2**min(6,failures-1))
            message = f"Network/provider interruption ({status or type(exc).__name__}); retry in {wait}s"
        with db:
            put(db,"status",message)
            put(db,"heartbeat",now())
        print(now(), summary(db), flush=True)
        time.sleep(wait)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare","run","status","watch","export"])
    args = p.parse_args()
    os.umask(0o077)
    if args.action in ("status","watch","export") and not (DATA/"progress.sqlite3").exists():
        sys.exit("Run prepare in the coordinator checkout first.")
    db = db_open()
    if args.action in ("status","watch"):
        while True:
            if args.action=="watch" and sys.stdout.isatty():
                print("\033[2J\033[H", end="")
            print(f"Starfield · {PROFILE} · corpus labeling",flush=True)
            print(summary(db),flush=True)
            print("Last worker update:", setting(db,"heartbeat","not started"),flush=True)
            for row in reversed(db.execute("SELECT at,detail FROM events ORDER BY id DESC LIMIT 5").fetchall()):
                print(*row,flush=True)
            if args.action=="status":
                return
            time.sleep(5)
    if args.action=="export":
        print(export(db,DATA))
        return
    with (DATA/"worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("A worker already owns this checkout. Use status or watch.")
        prepare(db)
        if args.action=="prepare":
            print(summary(db))
            return
        try:
            if int(setting(db, "validation_reserve", 0)):
                raise ValueError("Validation Batch comparison still has an open reservation. Resume validation_batch.py.")
            from openai import OpenAI
            from credential import keychain
            key = os.environ.get("OPENAI_CORPUS_API_KEY") or keychain()
            client = OpenAI(api_key=key,base_url="https://api.openai.com/v1",max_retries=0,timeout=90)
            return operate(db,DATA,client)
        except (ValueError,OSError,sqlite3.Error) as exc:
            with db:
                put(db,"status","Paused: "+str(exc))
                event(db,"Paused: "+str(exc))
            return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
