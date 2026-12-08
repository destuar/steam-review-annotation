"""Exercise the paid-job boundaries using local fakes and a temporary SQLite journal."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("corpus", ROOT/"runs/corpus-m2-v8/corpus.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.db = c.db_open(self.base)
        self.addCleanup(self.db.close)
        with self.db:
            c.put(self.db, "run", "unit-test")
            self.db.executemany("INSERT INTO reviews(id,text,ceiling) VALUES(?,?,?)",
                                [(str(i), "text "+str(i), 10_000_000) for i in range(4)])
        self.jid = c.new_job(self.db)
        self.client = Mock()
        self.client.files.create.return_value.id = "file-1"
        self.remote = SimpleNamespace(id="batch-1",input_file_id="file-1",status="in_progress",
                                      metadata={"run":"unit-test","job":self.job()["tag"]},errors=None)
        self.client.batches.create.return_value = self.remote

    def job(self):
        return self.db.execute("SELECT * FROM jobs WHERE id=?", (self.jid,)).fetchone()

    def record(self, i, label):
        return {"custom_id":str(i),"response":{"status_code":200,"body":{"id":f"resp_{i}","model":c.MODEL,
                "status":"completed","usage":{"input_tokens":100,"output_tokens":14},
                "output":[{"type":"message","content":[{"type":"output_text","text":json.dumps({"label":label,"confidence":20})}]}]}}}

    def test_lost_acknowledgement_is_reconciled_without_resubmission(self):
        try:
            import openai, httpx
        except ImportError:
            self.skipTest("SDK required for submission test")
        self.client.batches.create.side_effect = openai.APIConnectionError(request=httpx.Request("POST","https://example.test"))
        with self.assertRaises(openai.APIConnectionError):
            c.submit(self.db,self.client,self.job())
        self.assertEqual(self.job()["state"],"creating")
        self.client.batches.list.return_value = []
        c.recover(self.db,self.client,self.job())
        self.assertEqual(self.job()["state"],"creating")
        self.client.batches.list.return_value = [self.remote]
        c.recover(self.db,self.client,self.job())
        self.assertEqual(self.job()["remote_id"],"batch-1")
        self.client.batches.create.assert_called_once()
        self.assertEqual(c.money(self.db)[2],40_000_000)

    def test_partial_batch_resume_and_budget(self):
        records = [self.record(2,0), self.record(0,1),
                   {"custom_id":"3","response":None,"error":{"code":"batch_expired"}},
                   self.record(1,"1")]
        path = self.base/"out"
        path.write_bytes(b"\n".join(c.encoded(r) for r in records))
        self.remote.status="expired"
        c.settle(self.db,self.job(),self.remote,[path])
        expected=[("0","valid",1),("1","error",None),("2","valid",0),("3","ready",None)]
        with sqlite3.connect(self.base/"progress.sqlite3") as other:
            self.assertEqual(other.execute("SELECT id,state,label FROM reviews ORDER BY id").fetchall(),expected)
        self.assertEqual(c.money(self.db),(960000,510000,0))
        retry=c.new_job(self.db)
        self.assertEqual([r["id"] for r in c.members(self.db,retry)],["3"])
        self.assertEqual(len(c.export(self.db,self.base).read_text().splitlines()),5)

    def test_incomplete_or_duplicate_results_do_not_commit(self):
        path=self.base/"out"
        self.remote.status="completed"
        for records in ([self.record(0,1)], [self.record(0,1),self.record(0,1)], [self.record(77,1)]):
            path.write_bytes(b"\n".join(c.encoded(r) for r in records))
            with self.assertRaises(ValueError):
                c.settle(self.db,self.job(),self.remote,[path])
            self.assertEqual(c.money(self.db),(0,0,40_000_000))
            self.assertEqual(self.db.execute("SELECT count(*) FROM reviews WHERE label IS NOT NULL").fetchone()[0],0)

    def test_artifacts_survive_interrupted_download_and_resume(self):
        self.remote.status="completed"
        self.remote.request_counts=SimpleNamespace(completed=4,failed=0)
        self.remote.output_file_id="out"
        self.remote.error_file_id="errors"
        self.remote.model_dump_json=lambda: '{"status":"completed"}'
        self.client.batches.retrieve.return_value=self.remote
        records=b"\n".join(c.encoded(self.record(i,i%2)) for i in (3,1,0,2))
        self.client.files.content.side_effect=[SimpleNamespace(read=lambda:records), ConnectionError("offline")]
        with self.assertRaises(ConnectionError):
            c.poll(self.db,self.base,self.client,self.job())
        self.assertEqual(c.money(self.db)[2],40_000_000)
        self.assertEqual((self.base/"raw"/self.job()["tag"]/"output.jsonl").read_bytes(),records)
        self.client.files.content.reset_mock()
        self.client.files.content.side_effect=[SimpleNamespace(read=lambda:b"")]
        c.poll(self.db,self.base,self.client,self.job())
        self.client.files.content.assert_called_once_with("errors")
        self.assertEqual(self.job()["state"],"done")
        self.assertIsNone(c.new_job(self.db))

    def test_shared_validation_reservation_blocks_more_paid_work(self):
        with self.db:
            c.put(self.db,"validation_reserve",c.CAP-40_000_000)
            self.db.execute("INSERT INTO reviews(id,text,ceiling,state,label) VALUES('done','x',1,'valid',1)")
            self.db.execute("INSERT INTO reviews(id,text,ceiling) VALUES('new','x',1)")
        self.assertEqual(c.money(self.db)[2],c.CAP)
        self.assertIsNone(c.new_job(self.db))

    def test_v8_confidence_survives_settlement_and_export(self):
        import csv
        with patch.object(c, "WITH_CONFIDENCE", True), patch.object(c, "PROFILE", "experiment-4-v08"):
            db = c.db_open(self.base)
            self.addCleanup(db.close)
            records = []
            for i, confidence in enumerate([0, 20, True, 21]):
                record = self.record(i, i % 2)
                body = record["response"]["body"]
                body["output"][0]["content"][0]["text"] = json.dumps({"label":i % 2, "confidence":confidence})
                body["usage"]["input_tokens_details"] = {"cached_tokens":10,"cache_write_tokens":0}
                records.append(record)
            output = self.base/"responses.jsonl"
            output.write_bytes(b"\n".join(c.encoded(r) for r in records))
            self.remote.status = "completed"
            c.settle(db, self.job(), self.remote, [output])
            with c.export(db, self.base).open() as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual([r["confidence"] for r in rows], ["0","20","",""])
            self.assertEqual([r["label"] for r in rows], ["0","1","",""])
            self.assertEqual([r["status"] for r in rows], ["valid","valid","error","error"])
            self.assertTrue(all(r["prompt"]=="experiment-4-v08" for r in rows))
            self.assertEqual(c.money(db), (642000,642000,0))

    def test_reservations_cover_other_inflight_jobs(self):
        with self.db:
            self.db.execute("INSERT INTO jobs(tag,state,ceiling,upper_cost) VALUES('prior','done',0,?)",
                            (c.CAP-40_000_000,))
            self.db.execute("INSERT INTO reviews(id,text,ceiling,state,label) VALUES('done','x',1,'valid',1)")
            self.db.execute("INSERT INTO reviews(id,text,ceiling) VALUES('new','x',1)")
        self.assertIsNone(c.new_job(self.db))

    def test_payload_is_archived_protocol_and_only_review_text(self):
        line=json.loads(c.content(self.db,self.jid).splitlines()[0])
        self.assertEqual(line["body"],{**c.archived_request(),"input":"text 0"})
        self.assertEqual(line["custom_id"],"0")
