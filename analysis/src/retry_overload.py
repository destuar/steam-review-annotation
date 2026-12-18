"""Requeue only unanswered 503s from this job's downloaded error files, retaining every prior cost reserve."""

import json
import sqlite3
import os
from production_batch import JOURNAL, SETTINGS, worker, freeze, N


def main():
    os.umask(0o077)
    freeze()
    with sqlite3.connect(JOURNAL / "progress.sqlite3", timeout=20) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        assert worker.setting(db, "config") == worker.sha(SETTINGS.read_bytes()) == worker.CFG_HASH
        assert int(worker.setting(db, "cap")) == worker.CAP
        assert db.execute("select count(*) from reviews").fetchone()[0] == N
        before = worker.money(db)
        assert before[0] + before[2] <= worker.CAP
        ids = db.execute(
            """select r.id,r.seq,r.tries,j.id as jid,j.tag,j.remote_id from reviews r
         join members m on r.seq=m.review join jobs j on m.job=j.id
         where r.state='error' and r.reason='server_is_overloaded' and r.tries<?
         and r.response_id is null and r.label is null and r.confidence is null
         and j.state='done' and j.id=(select max(job) from members where review=r.seq)""",
            (worker.MAX_TRIES,),
        ).fetchall()
        records = {}
        for r in ids:
            if r["jid"] not in records:
                raw = JOURNAL / "raw" / r["tag"]
                receipt = json.loads((raw / "batch.json").read_bytes())
                assert receipt["id"] == r["remote_id"] and receipt["status"] in (
                    "completed",
                    "expired",
                )
                assert receipt["metadata"]["run"] == worker.setting(db, "run")
                assert receipt["metadata"]["job"] == r["tag"]
                records[r["jid"]] = {
                    v["custom_id"]: v
                    for v in map(json.loads, (raw / "errors.jsonl").read_bytes().splitlines())
                }
            raw_record = records[r["jid"]][r["id"]]
            result = raw_record["response"]
            assert (
                result["status_code"] == 503
                and result["body"]["error"]["code"] == "server_is_overloaded"
            )
            assert not result["body"].get("id") and not result["body"].get("output")
            rows = db.execute(
                """update reviews set state='ready' where seq=? and state='error'
              and response_id is null and label is null and tries=?""",
                (r["seq"], r["tries"]),
            ).rowcount
            assert rows == 1
        assert before == worker.money(db)
        if ids:
            worker.event(
                db,
                f"Requeued {len(ids)} unanswered HTTP 503 requests after verifying archived errors. Prior reservations retained.",
            )
        else:
            print("No eligible provider overload errors.")


if __name__ == "__main__":
    main()
