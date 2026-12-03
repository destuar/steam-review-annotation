"""Recompute the M2 tables and charts from saved responses without API access."""
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

from loop import OUT, ROOT, HERE, CONFIG, api, score, table
from protocol import reference, should_stop, initial_prompt, REFERENCE
from run import current
sys.path.append(str(HERE.parent / "validation"))
from workflow import interval, f1
from plot import development_chart


def read(path):
    return json.loads(path.read_bytes())


def check_split(folder, split, prompt, manifest, response_ids):
    directory = folder / split
    inputs, gold = reference(split)
    events = [json.loads(line) for line in (directory / "attempts.jsonl").read_bytes().splitlines()]
    valid = [e for e in events if e["outcome"] == "valid"]
    assert [e["id"] for e in valid] == list(gold)
    signature = api.digest(api.encoded(manifest) + prompt.encode())
    with (directory / "predictions.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len(inputs)
    pred, confidence, errors = {}, {}, []
    for unit, event, row in zip(inputs, valid, rows):
        uid = unit["id"]
        body = api.encoded({**CONFIG["request"], "instructions":prompt, "input":unit["text"]})
        assert api.digest(body) == event["request_sha256"] and event["protocol_sha256"] == signature
        assert event["response_id"] and event["response_id"] not in response_ids
        response_ids.add(event["response_id"])
        assert all(str(event[k]) == v for k,v in row.items())
        pred[uid], confidence[uid] = event["prediction"], event["confidence"]
        assert json.loads(event["output_text"]) == {"label":pred[uid], "confidence":confidence[uid]}
        assert type(confidence[uid]) is int and 0 <= confidence[uid] <= 20 and pred[uid] in (0,1)
        if pred[uid] != gold[uid]:
            errors.append(dict(index=len(errors)+1, gold=gold[uid], prediction=pred[uid],
                               outcome="FP" if pred[uid] else "FN", text=unit["text"]))
    metrics = score(gold, pred)
    assert metrics == read(directory / "metrics.json") and errors == read(directory / "errors.json")
    (tn,fp),(fn,tp) = metrics["confusion"]["counts"]
    useful = metrics["per_class"]["useful"]
    summary = dict(version=folder.name, split=split, n=len(gold), tn=tn, fp=fp, fn=fn, tp=tp,
                   precision=useful["precision"], recall=useful["recall"], useful_f1=useful["f1"],
                   accuracy=metrics["accuracy"], macro_f1=metrics["macro_f1"])
    bands = []
    for low, high in [(0,5),(6,10),(11,15),(16,20)]:
        ids = [uid for uid in gold if low <= confidence[uid] <= high]
        correct = sum(gold[uid] == pred[uid] for uid in ids)
        bands.append(dict(version=folder.name, split=split, band=f"{low}–{high}", n=len(ids),
                          correct=correct, accuracy=correct/len(ids) if ids else None))
    return summary, bands, pred, errors, events


def validation_draws():
    study, phase = current(validation=True)
    strata = {}
    for row in study["draw"][phase]:
        strata.setdefault(row["band"], []).append(row["id"])
    rng = random.Random(33206)
    return [[uid for group in strata.values() for uid in rng.choices(group, k=len(group))]
            for _ in range(2000)]


def charts(scores):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MultipleLocator, FormatStrFormatter
    from matplotlib import rc_context
    dev = {r["version"]:r["useful_f1"] for r in scores if r["split"]=="development"}
    val = [r for r in scores if r["split"]=="validation"]
    fig = development_chart(dev)
    fig.savefig(HERE / "development-useful-f1.png", dpi=220)
    plt.close(fig)
    x = list(range(1,len(val)+1))
    y = [r["useful_f1"] for r in val]
    peak = y.index(max(y))
    low = [r["lower_95"] for r in val]
    high = [r["upper_95"] for r in val]
    teal, slate, ink = "#075B55", "#556273", "#17262C"
    fig, ax = plt.subplots(figsize=(max(9.6,len(val)*.66),5.6))
    fig.subplots_adjust(left=.095,right=.955,bottom=.20,top=.73)
    fig.text(.093,.90,"Identifying useful feedback in Steam reviews",fontsize=21,weight="bold",color=ink)
    fig.text(.095,.84,"Starfield   ·   M2 actionability codebook   ·   100 reviews per split",fontsize=11,color=slate)
    ax.set_axisbelow(True)
    ax.grid(axis="y",color="#D6DCDF",linewidth=.65)
    ax.fill_between(x,low,high,color="#DEF0ED",linewidth=0,zorder=0)
    ax.plot(x,list(dev.values()),"o--",color=slate,markerfacecolor="white",label="Development",lw=1.7)
    ax.plot(x,y,"o-",color=teal,label="Validation",lw=2.4)
    ax.scatter(peak+1,y[peak],s=104,facecolor="white",edgecolor=teal,linewidth=2.1,zorder=5)
    ax.legend(loc="lower left",bbox_to_anchor=(-.01,1.01),ncol=2,frameon=False,borderaxespad=0)
    ax.text(1,1.07,f"Best validation   V{peak+1}  ·  {max(y):.3f}",ha="right",color=teal,
            transform=ax.transAxes,weight="bold",fontsize=11)
    ax.set(xticks=x,xticklabels=[v.upper() for v in dev],xlim=(.86,len(x)+.14),
           ylim=(min(min(low),min(dev.values()))//.05*.05-.005,1.005),
           xlabel="Prompt version",ylabel="Useful-class F1")
    ax.yaxis.set_major_locator(MultipleLocator(.05))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=7,colors=slate)
    fig.text(.095,.048,"Shading shows pointwise 95% bootstrap intervals for validation F1. Validation guided early stopping.",
             fontsize=9.3,color=slate)
    fig.savefig(HERE / "useful-f1.png",dpi=220)
    with rc_context({"svg.hashsalt":"m2-starfield"}):
        fig.savefig(HERE / "useful-f1.svg",metadata={"Date":None})
    plt.close(fig)


def main():
    manifest = read(OUT / "protocol.json")
    for name, digest in manifest["sha256"].items():
        assert api.digest((REFERENCE / name).read_bytes()) == digest
    assert manifest["classifier"] == CONFIG and manifest["baseline"] == initial_prompt()
    selection = read(OUT / "selection.json")
    scores, bands, history, validation = [], [], [], []
    draws = validation_draws()
    _, gold = reference("validation")
    assert set(draws[0]).issubset(gold)
    ids, usage = set(), Counter()
    for n in range(1,selection["version"]+1):
        folder = OUT / f"v{n}"
        prompt = (folder / "prompt.txt").read_text()
        decision = read(folder / "decision.json")
        assert decision["prompt_sha256"] == api.digest(prompt.encode())
        if n == 1:
            assert prompt == initial_prompt()
        else:
            request = read(folder / "optimizer-request.json")
            assert request["instructions"] == manifest["optimizer"]
            payload = json.loads(request["input"])
            best = max(history,key=lambda r:r["f1"])
            assert payload == dict(previous_prompt=previous, development_history=history, errors=misses,
                                   best_development_prompt=(OUT / best["version"] / "prompt.txt").read_text())
            response = read(folder / "optimizer-response.json")
            revision = read(folder / "revision.json")
            assert revision == json.loads(response["output_text"])
            assert sorted(e["index"] for e in revision["error_reviews"]) == list(range(1,len(misses)+1))
            assert prompt == initial_prompt() + "\n## Decision guidance\n\n" + revision["instructions"].strip() + "\n"
            usage.update({k:v for k,v in response["usage"].items() if isinstance(v,int)})
        previous = prompt
        for split in ("development","validation"):
            row, bins, pred, errors, events = check_split(folder,split,prompt,manifest,ids)
            for e in events:
                usage.update({k:v for k,v in (e.get("usage") or {}).items() if isinstance(v,int)})
            assert decision[split+"_f1"] == row["useful_f1"]
            row.update(lower_95=None,upper_95=None)
            if split == "development":
                misses = errors
                history.append(dict(version=folder.name,f1=row["useful_f1"],
                                    matrix=[[row["tn"],row["fp"]],[row["fn"],row["tp"]]]))
            else:
                row["lower_95"],row["upper_95"] = interval([f1(gold,pred,draw) for draw in draws])
                validation.append(row["useful_f1"])
            bands.extend(bins)
            scores.append(row)
        peak = validation.index(max(validation))
        assert decision["consecutive_non_improvements"] == n-peak-1
        assert decision["best_version"] == peak+1 and decision["best_validation_f1"]==validation[peak]
        assert decision["stop"] == should_stop(validation) == (n == selection["version"])
    assert decision == selection
    table(HERE / "scores.csv",scores)
    table(HERE / "confidence.csv",bands)
    charts(scores)
    print("Verified",len(ids),"unique classifications and",n-1,"revisions.",usage)


if __name__ == "__main__":
    main()
