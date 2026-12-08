"""Rebuild publication tables offline from the frozen prompt-optimization archive."""
import csv
import json
import random
from collections import Counter
from statistics import mean

from study import stop_at_checkpoint, HERE, OUT, CONFIG, N, REFERENCE, api, baseline, contrasts, manifest, reference, request, score, table
from run import current
from evaluate import ratio


def f1(gold, pred, ids):
    tp = fp = fn = 0
    for uid in ids:
        p, y = pred[uid], gold[uid]
        tp += p == y == 1
        fp += p == 1 and y == 0
        fn += p == 0 and y == 1
    return ratio(2 * tp, 2 * tp + fp + fn)


def interval(values):
    valid = sorted(v for v in values if v is not None)
    if len(valid) < .95 * len(values):
        return [None, None]
    def quantile(p):
        pos = (len(valid) - 1) * p
        low = int(pos)
        return valid[low] + (valid[min(low + 1, len(valid) - 1)] - valid[low]) * (pos - low)
    return [quantile(.025), quantile(.975)]


def read(path):
    return json.loads(path.read_bytes())


def draws_for_validation():
    study, phase = current(validation=True)
    groups = {}
    for row in study["draw"][phase]:
        groups.setdefault(row["band"], []).append(row["id"])
    rng = random.Random(33206)
    return [[uid for group in groups.values() for uid in rng.choices(group,k=len(group))]
            for _ in range(2000)]


def usage(event):
    values = event["usage"]
    details = values["input_tokens_details"]
    writes = details.get("cache_write_tokens_details") or {}
    cost = (values["input_tokens"]*2 + values["output_tokens"]*10
            - details["cached_tokens"]*1.9 + writes.get("ttl_30m_tokens",0)*.5
            + writes.get("ttl_12h_tokens",0)*3) / 1_000_000
    return Counter(input_tokens=values["input_tokens"],output_tokens=values["output_tokens"],
                   cached_tokens=details["cached_tokens"],write_30m=writes.get("ttl_30m_tokens",0),
                   write_12h=writes.get("ttl_12h_tokens",0),estimated_usd=cost,calls=1)


def verify_response(event, seen):
    raw = json.loads(event["raw_response"])
    assert raw["id"] == event["response_id"] and raw["id"] not in seen
    seen.add(raw["id"])
    assert raw["status"] == "completed" and raw["usage"] == event["usage"]
    assert raw["model"].startswith(CONFIG["request"]["model"])
    output = "".join(part["text"] for item in raw["output"] if item["type"]=="message"
                     for part in item["content"] if part["type"]=="output_text")
    assert output == event["output_text"]
    return json.loads(output)


def verify_split(folder,split,prompt,plan,seen,draws):
    units,gold = reference(split)
    study,phase = current(validation=split=="validation")
    assert units == [dict(id=u["id"],text=u["text"]) for u in study["draw"][phase]]
    sub = folder / split
    events = [json.loads(line) for line in (sub/"attempts.jsonl").read_bytes().splitlines()]
    valid = [e for e in events if e["outcome"]=="valid"]
    assert [e["id"] for e in valid] == list(gold)
    signature = api.digest(api.encoded(plan)+prompt.encode())
    rows, counts, tokens = [], Counter(), Counter()
    for unit,event in zip(units,valid):
        uid = unit["id"]
        body = api.encoded({**CONFIG["request"],"instructions":prompt,"input":unit["text"]})
        assert event["request_sha256"]==api.digest(body) and event["protocol_sha256"]==signature
        result = verify_response(event,seen)
        y,p,c = gold[uid],event["prediction"],event["confidence"]
        assert result==dict(label=p,confidence=c) and type(c) is int and c in range(21)
        assert type(p) is int and p in (0,1)
        rows.append(dict(id=uid,gold=y,prediction=p,confidence=c,outcome=[["TN","FP"],["FN","TP"]][y][p],
                         response_id=event["response_id"]))
        counts[c,y==p]+=1
        tokens.update(usage(event))
    table(sub/"predictions.csv",rows)
    pred = {r["id"]:r["prediction"] for r in rows}
    metrics = score(gold,pred)
    assert metrics == read(sub/"metrics.json")
    (tn,fp),(fn,tp) = metrics["confusion"]["counts"]
    useful = metrics["per_class"]["useful"]
    def avg(correct):
        values = [r["confidence"] for r in rows if (r["gold"]==r["prediction"])==correct]
        return mean(values) if values else None
    lo,hi = interval([f1(gold,pred,ids) for ids in draws]) if split=="validation" else (None,None)
    summary = dict(version=folder.name,split=split,tn=tn,fp=fp,fn=fn,tp=tp,precision=useful["precision"],
                   recall=useful["recall"],useful_f1=useful["f1"],non_useful_f1=metrics["per_class"]["non_useful"]["f1"],
                   macro_f1=metrics["macro_f1"],accuracy=metrics["accuracy"],fpr=fp/(fp+tn),fnr=fn/(fn+tp),
                   mean_correct=avg(True),mean_incorrect=avg(False),lower_95=lo,upper_95=hi,
                   started_utc=min(e["started_utc"] for e in events),finished_utc=max(e["finished_utc"] for e in events),
                   attempts=len(events))
    histogram = [dict(version=folder.name,split=split,confidence=c,correct=counts[c,True],incorrect=counts[c,False])
                 for c in range(21)]
    return rows,summary,histogram,tokens


def paired_summary(summary, draws):
    """Summarize repeated errors and paired changes from V1 on fixed reviews."""
    patterns, changes = [], []
    for split in ("development","validation"):
        _,gold = reference(split)
        with (REFERENCE/(split+".csv")).open(newline="") as stream:
            source = {r["id"]:r["decision_source"] for r in csv.DictReader(stream)}
        predictions = []
        for row in (s for s in summary if s["split"]==split):
            with (OUT/row["version"]/split/"predictions.csv").open(newline="") as stream:
                pred = {r["id"]:int(r["prediction"]) for r in csv.DictReader(stream)}
            predictions.append(pred)
            if split == "validation":
                scores = [f1(gold,pred,ids) for ids in draws]
                if len(predictions)==1:
                    base = scores
                delta = [x-y for x,y in zip(scores,base) if x is not None and y is not None]
                lo,hi = interval(delta)
                changed = [uid for uid in gold if pred[uid]!=predictions[0][uid]]
                fixed = sum(pred[uid]==gold[uid] for uid in changed)
                changes.append(dict(version=row["version"],corrected=fixed,new_errors=len(changed)-fixed,
                                    delta_f1=f1(gold,pred,gold)-f1(gold,predictions[0],gold),
                                    lower_95=lo,upper_95=hi))
        for uid,target in gold.items():
            missed = [str(i) for i,pred in enumerate(predictions,1) if pred[uid]!=target]
            patterns.append(dict(split=split,id=uid,gold=target,decision_source=source[uid],
                                 error_count=len(missed),missed_versions=" ".join(missed)))
    table(HERE/"review-history.csv",patterns)
    table(HERE/"validation-change.csv",changes)


def audit(n=None):
    completed = HERE/"selection.json"
    if n is None:
        n = read(completed)["version"]
    plan = read(HERE/"protocol.json")
    assert plan == manifest()
    seen, hashes = set(), set()
    draws = draws_for_validation()
    units, _ = reference("development")
    prompt = baseline()
    history, summary, confidence, errors, costs, revisions = [], [], [], [], [], []
    traces = {"development":[],"validation":[]}
    for i in range(1,n+1):
        folder = OUT/f"v{i:02}"
        assert prompt == (folder/"prompt.txt").read_text()
        fingerprint = api.digest(prompt.encode())
        assert fingerprint not in hashes
        hashes.add(fingerprint)
        decision = read(folder/"decision.json")
        assert fingerprint == decision["prompt_sha256"]
        for split in traces:
            rows,stats,hist,tokens = verify_split(folder,split,prompt,plan,seen,draws)
            confidence.extend(hist)
            assert stats["useful_f1"]==decision[split+"_f1"]
            series = traces[split]
            value = stats["useful_f1"]
            stats["delta_previous"] = value-series[-1] if series else None
            stats["delta_prior_best"] = value-max(series) if series else None
            series.append(value)
            stats["best_so_far"] = series.index(max(series))+1
            summary.append(stats)
            costs.append(dict(version=folder.name,stage=split,**tokens))
            if split=="development":
                dev_rows = rows
                history.append(dict(version=folder.name,f1=value,
                                    matrix=[[stats["tn"],stats["fp"]],[stats["fn"],stats["tp"]]]))
        assert decision["best_validation"] == stats["best_so_far"]
        assert decision["best_development"] == max(history,key=lambda r:r["f1"])["version"]
        misses = contrasts(dev_rows,units)
        final = i==N or stop_at_checkpoint(traces["validation"])
        assert not final or i==n
        assert read(folder/"optimizer-request.json") == request(i,prompt,history,misses,final=final)
        event = read(folder/"optimizer-response.json")
        analysis = verify_response(event,seen)
        assert analysis == read(folder/"analysis.json")
        costs.append(dict(version=folder.name,stage="final audit" if final else "revision",**usage(event)))
        reviews = sorted(analysis["reviews"],key=lambda e:e["index"])
        assert [e["index"] for e in reviews]==list(range(1,len(misses)+1))
        wrong = [r for r in dev_rows if r["outcome"].startswith("F")]
        for r,assessment in zip(wrong,reviews):
            errors.append(dict(version=folder.name,id=r["id"],outcome=r["outcome"],confidence=r["confidence"],
                               **assessment))
        revisions.append(dict(version=folder.name,prompt_sha256=fingerprint,
                              best_dev_anchor=decision["best_development"],next_version=None if final else i+1,
                              strategy="Final audit" if final else plan["strategies"][i-1],
                              **{k:analysis[k] for k in ("patterns","hypothesis","change","rationale")}))
        if not final:
            assert analysis["guidance"].strip()
            prompt = baseline()+"\n## Decision guidance\n\n"+analysis["guidance"].strip()+"\n"
    if completed.exists() and n==read(completed)["version"]:
        assert final
        assert decision == read(HERE/"selection.json")
        assert len(seen)==n*201
        paired_summary(summary,draws)
        for name,records in [("scores",summary),("confidence",confidence),("development-errors",errors),
                             ("usage",costs),("revision-log",revisions)]:
            table(HERE/(name+".csv"),records)
        categories = Counter((r["version"],r["category"]) for r in errors)
        table(HERE/"error-frequencies.csv",[dict(version=v,category=c,count=count)
                                           for (v,c),count in sorted(categories.items())])
        conflicts = [r for r in errors if r["possible_label_conflict"]]
        if conflicts:
            table(HERE/"possible-label-conflicts.csv",conflicts)
    print(f"Verified {len(seen)} responses, {len(errors)} indexed errors and {n} prompt hashes.")
    return summary,confidence,errors,costs


if __name__=="__main__":
    audit()
