import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evaluate
import run


class RaterNameTests(unittest.TestCase):
    def test_names_follow_the_frozen_roster_and_share_numeric_slots(self):
        names = ["Chen", "Ninja", "Diego"]
        for slot, name in enumerate(names):
            self.assertEqual(run.rater_slot(name.lower(), names), slot)
            self.assertEqual(run.rater_slot(str(slot + 1), names), slot)
        with self.assertRaisesRegex(ValueError, "Unknown rater"):
            run.rater_slot("unknown", names)


class CheckpointTests(unittest.TestCase):
    def test_reopen_abort_and_stale_saves_keep_committed_work(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(run, "ROOT", Path(folder)):
            saved = {"answers": {"a": {"label": 0, "flag": True, "note": "example"}}, "index": 1}
            with run.checkpoint_db() as db:
                self.assertEqual(run.load_checkpoint(db, "diego")["revision"], 0)
                run.save_checkpoint(db, "diego", 0, saved)
            with self.assertRaisesRegex(ValueError, "Reload"):
                with run.checkpoint_db() as db:
                    run.save_checkpoint(db, "diego", 0, {})
            with self.assertRaises(RuntimeError):
                with run.checkpoint_db() as db:
                    run.save_checkpoint(db, "diego", 1, {})
                    raise RuntimeError("interrupt before commit")
            with run.checkpoint_db() as db:
                self.assertEqual(run.load_checkpoint(db, "diego"), {"revision": 1, "data": saved})
                self.assertIsNone(run.load_checkpoint(db, "chen")["data"])


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.study = {"id":"fixture","frameFingerprint":"abc","draw":{"main":[{"id":"a"},{"id":"b"}]},"rounds":{}}
        r = {"version":"M1","frozen":"2026-01-01","book":{"question":"Fixture"},"tokens":["t0","t1","t2"],"returns":[],"decisions":{}}
        self.study["rounds"]["main"]=r
        for slot in range(3):
            votes=[{"id":uid,"label":int(uid=="a" and slot!=1),"flag":False,"note":"","time":"2026-01-01"} for uid in ("a","b")]
            r["returns"].append({"type":"rwb-return-v1","study":"fixture","phase":"main","slot":slot,"version":"M1","token":r["tokens"][slot],"submitted":"2026-01-01","answers":votes})
        self.protocol = copy.deepcopy(self.study)
        self.protocol["rounds"]["main"]["returns"]=[None]*3

    def read(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"study.json"
            path.write_text(json.dumps(self.study))
            return evaluate.load_gold(path,self.protocol)

    def test_requires_resolved_independent_gold(self):
        with self.assertRaisesRegex(ValueError,"Unresolved"): self.read()
        r=self.study["rounds"]["main"]
        r["decisions"]["a"]={"label":0,"by":"team","reason":"discussion"}
        self.assertEqual(self.read(),{"a":0,"b":0})
        r["returns"][0]["answers"][1]["flag"]=True
        with self.assertRaisesRegex(ValueError,"Unresolved"): self.read()
        r["returns"][2]=None
        with self.assertRaisesRegex(ValueError,"three"): self.read()

    def test_prediction_coverage(self):
        gold={"a":0,"b":1}
        for rows in ("a,0","a,0\na,1","a,0\nb,no","a,0\nb,1\nc,0"):
            with self.assertRaises(ValueError):
                evaluate.load_predictions(("id,prediction\n"+rows).encode(),gold)
        self.assertEqual(evaluate.load_predictions(b"id,prediction\nb,1\na,0\n",gold),gold)

    def test_binary_metrics(self):
        m=evaluate.score({"a":0,"b":1,"c":1,"d":0},{"a":0,"b":0,"c":1,"d":0})
        self.assertEqual(m["confusion"]["counts"],[[2,0],[1,1]])
        self.assertEqual(m["accuracy"],.75)
        self.assertAlmostEqual(m["macro_f1"],(.8+2/3)/2)
        self.assertIsNone(evaluate.score({"a":1},{"a":1})["macro_f1"])

    def test_atomic_return_retries(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"sub"/"rater-1.json"
            run.atomic_json(p,{"a":1},immutable=True)
            run.atomic_json(p,{"a":1},immutable=True)
            with self.assertRaises(ValueError): run.atomic_json(p,{"a":0},immutable=True)
            self.assertEqual(run.read_json(p),{"a":1})
