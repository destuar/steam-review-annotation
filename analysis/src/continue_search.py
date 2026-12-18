"""Prospective extension after round five. Reuse frozen decisions and stop after two nonimproving rounds."""

import argparse
import csv
import fcntl
import hashlib
import json
import os
import re
import time
from pathlib import Path
from human_data import ROOT, OUT, human_rows, allocate
import prompt_rerun as p
from prompt_rerun import api, study

import retained_search as first
from retained_search import POLICY, SCHEMA, reference, prompt_for, value

SOURCE = first.D
D = ROOT / "outputs/11_extension"
PRIVATE = ROOT / ".local/extension"
MAX = 15
PATIENCE = 2
BUDGET = 1.31  # Initial filing. The classifier protocol remains identical on resume.
ADDITIONAL_AUTHORIZATION = 5.0
BASE = p.BASE
STRATEGIES = (
    list(first.STRATEGIES)
    + [
        "Compare the current false alarms and misses. Test a minimal revision and another grounded in contrasts between the two groups.",
        "Concentrate on the strongest counterexample to the current decision rule. Protect cases classified correctly by the retained prompt.",
        "Inspect overcorrection between rounds using only the development outcomes. Try two simpler alternatives.",
        "Find the shortest general rule supported by the surviving errors. Avoid exceptions specific to an individual example.",
        "Look for a distinct recurring error pattern and try to eliminate it without disturbing the current correct boundary.",
    ]
    * 2
)


def propose(step, current, errors, past, key):
    parent = PRIVATE / "edits" / str(step)
    parent.mkdir(exist_ok=True, parents=True)
    content = dict(
        retained_prompt=current,
        errors=errors,
        previous_attempts=past,
        approach=STRATEGIES[step - 1],
    )
    req = dict(
        model="gpt-6.2-sol",
        reasoning={"effort": "medium"},
        tools=[],
        store=False,
        max_output_tokens=5200,
        instructions=POLICY,
        input=json.dumps(content, ensure_ascii=False),
        text={
            "format": dict(
                type="json_schema", name="candidate_guidance", strict=True, schema=SCHEMA
            )
        },
    )
    api.save(parent / "request.json", req)
    output = parent / "response.json"
    if not output.exists():
        for j in range(8):
            obj = api.call(api.encoded(req), key, 240, archive_response=True)
            if obj.get("outcome") == "transient":
                api.save(parent / f"transport_{time.time_ns()}.json", obj)
                time.sleep(min(20, 2 ** (j + 1)))
                continue
            if (
                obj.get("status") != "completed"
                or obj.get("refusals")
                or not obj.get("model", "").startswith("gpt-6.2-sol")
            ):
                api.save(parent / f"problem_{time.time_ns()}.json", obj)
                raise ValueError("Unusable editor response")
            api.save(output, obj)
            break
        else:
            raise ValueError("Transient edit failure")
    record = json.loads(json.loads(output.read_text())["output_text"])
    pair = [record["guidance_" + letter].strip() for letter in "ab"]
    assert len(set(pair)) == 2
    for g in pair:
        assert len(g.split()) <= 160 and not re.search(
            r"1716740-|starfield|bethesda|https?://", g, re.I
        )
    return pair


def run(execute):
    rows = human_rows()
    fold = allocate(rows)
    samples = {}
    for g, name in zip("ABC", ("development", "validation", "test")):
        part = [r for r, t in zip(rows, fold) if t == g]
        samples[name] = (
            [dict(id=r["review_id"], text=r["text"]) for r in part],
            {r["review_id"]: r["useful"] for r in part},
        )
        assert {r["id"]: r["gold"] for r in reference(name)} == samples[name][1]
    assert BASE == (OUT / "prompt/v01/prompt.txt").read_text()
    plan = dict(
        prefix=5,
        patience=PATIENCE,
        stopping="Continue from the first lock, stop on two consecutive rounds without strict development improvement, perfect development F1, or safety limit.",
        prefix_sha256=api.digest((SOURCE / "selection.json").read_bytes()),
        assignment_seed=332,
        material_sha256=api.digest(api.encoded(samples)),
        start=BASE,
        classifier=p.CONFIG,
        editor=POLICY,
        strategies=STRATEGIES,
        schema=SCHEMA,
        rounds=MAX,
        proposals_per_round=2,
        editor_effort="medium",
        acceptance="Strictly higher unrounded development useful-class F1. On a tie between two improving siblings, prefer fewer whitespace-delimited guidance words, then candidate A. Keep the incumbent on ties.",
        validation="Score only new incumbents. Never pass validation results to the editor. Keep each incumbent's original prediction vector.",
        lock="Maximum validation useful F1 among retained prompts including the codebook, earliest round on a tie. No test calls before lock.",
        estimated_ceiling_usd=BUDGET,
        baseline="Reused the identical fixed codebook calls from the confidence study.",
    )
    D.mkdir(exist_ok=True, parents=True)
    api.save(D / "protocol.json", plan)
    if not execute:
        return
    p.PRIVATE = PRIVATE
    p.LIMIT = BUDGET + ADDITIONAL_AUTHORIZATION
    api.save(
        D / "allowance.json",
        dict(initial=BUDGET, additional=ADDITIONAL_AUTHORIZATION, aggregate_prompt_cap_usd=17),
    )
    ledger = PRIVATE / "cost.jsonl"
    p.spent = (
        sum(r["estimated_usd"] for r in map(json.loads, ledger.read_bytes().splitlines()))
        if ledger.exists()
        else 0
    )
    p.pending = 0
    assert (
        p.spent
        + json.loads((SOURCE / "evaluation.json").read_text())["estimated_usd"]
        + json.loads((OUT / "prompt/usage.json").read_text())["estimated_usd"]
        <= 17
    )
    key = os.getenv("OPENAI_CORPUS_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key:
        from credential import keychain

        key = keychain()
    api.call = p.guarded
    api.classify = p.resume_classify
    study.CONFIG = p.CONFIG
    study.HERE = PRIVATE
    study.ROOT = ROOT
    study.OUT = PRIVATE / "versions"
    study.OUT.mkdir(exist_ok=True)
    study.ThreadPoolExecutor = p.limited_pool

    def score(name, prompt, split):
        folder = study.OUT / name
        folder.mkdir(exist_ok=True)
        pub = D / name
        pub.mkdir(exist_ok=True)
        api.publish(pub / "prompt.txt", prompt.encode())
        preexisting = SOURCE / name / (split + ".csv")
        if preexisting.exists():
            assert prompt == (SOURCE / name / "prompt.txt").read_text()
            with preexisting.open() as f:
                output = [
                    {k: v if k == "id" else int(v) for k, v in row.items()}
                    for row in csv.DictReader(f)
                ]
        else:
            signature = api.digest(api.encoded(plan) + prompt.encode())
            _, output = study.classify(folder, split, prompt, samples[split], key, signature)
        results = [{k: t[k] for k in ("id", "gold", "prediction", "confidence")} for t in output]
        api.table(pub / (split + ".csv"), results)
        return [
            {**r, "outcome": [["TN", "FP"], ["FN", "TP"]][r["gold"]][r["prediction"]]}
            for r in results
        ]

    current = "r0"
    dev = score(current, BASE, "development")
    val = score(current, BASE, "validation")
    prompts = {current: BASE}
    scores = {current: value(val)["f1"]}
    tries = []
    curve = [
        dict(
            round=0,
            incumbent=current,
            accepted=True,
            development=value(dev)["f1"],
            validation=value(val)["f1"],
        )
    ]
    logs = []
    idle = 0
    for step in range(1, MAX + 1):
        parent = current
        errors = study.contrasts(dev, samples["development"][0])
        assert len(errors) == value(dev)["fp"] + value(dev)["fn"]
        if not errors:
            break
        if step <= 5:
            pair = [
                (SOURCE / f"r{step}{letter}" / "prompt.txt")
                .read_text()
                .split("## Decision guidance\n\n")[-1]
                .strip()
                for letter in "ab"
            ]
        else:
            pair = propose(step, prompts[current], errors, tries, key)
        pool = {}
        for letter, g in zip("ab", pair):
            name = f"r{step}{letter}"
            prompt = prompt_for(g)
            if prompt in prompts.values():
                twin = next(k for k, t in prompts.items() if t == prompt)
                results = list(csv.DictReader((D / twin / "development.csv").open()))
                results = [
                    {k: v if k == "id" else int(v) for k, v in row.items()} for row in results
                ]
                for row in results:
                    row["outcome"] = [["TN", "FP"], ["FN", "TP"]][row["gold"]][row["prediction"]]
                (D / name).mkdir(exist_ok=True)
                api.publish(D / name / "prompt.txt", prompt.encode())
                api.publish(
                    D / name / "development.csv", (D / twin / "development.csv").read_bytes()
                )
            else:
                results = score(name, prompt, "development")
            pool[name] = results
            prompts[name] = prompt
        chosen = max(pool, key=lambda n: (value(pool[n])["f1"], -len(prompts[n].split())))
        improved = value(pool[chosen])["f1"] > value(dev)["f1"]
        if improved:
            current, dev = chosen, pool[chosen]
            val = score(current, prompts[current], "validation")
            scores[current] = value(val)["f1"]
        for name, g in zip(pool, pair):
            metrics = value(pool[name])
            tries.append(dict(guidance=g, development=metrics, accepted=name == current))
            logs.append(
                dict(
                    round=step,
                    parent=parent,
                    name=name,
                    words=len(g.split()),
                    accepted=name == current,
                    **metrics,
                )
            )
        curve.append(
            dict(
                round=step,
                incumbent=current,
                accepted=improved,
                development=value(dev)["f1"],
                validation=value(val)["f1"],
            )
        )
        print("Retained", current, "on round", step, "estimated USD", round(p.spent, 4), flush=True)
        api.save(D / f"round_{step}.json", dict(summary=curve[-1], candidates=logs[-2:]))
        if step <= 5:
            assert json.loads((SOURCE / f"round_{step}.json").read_text()) == dict(
                summary=curve[-1], candidates=logs[-2:]
            )
        else:
            idle = 0 if improved else idle + 1
            if idle >= PATIENCE:
                break
    locked = max(scores, key=scores.get)
    api.save(
        D / "stopping.json",
        dict(
            round=step,
            stale_rounds=idle,
            reason=(
                "patience"
                if idle >= PATIENCE
                else "perfect score" if value(dev)["f1"] == 1 else "maximum rounds"
            ),
        ),
    )
    api.save(
        D / "selection.json",
        dict(
            selected=locked,
            validation=scores,
            history=curve,
            prompt_sha256=api.digest(prompts[locked].encode()),
        ),
    )
    api.table(D / "trajectory.csv", curve)
    api.table(D / "candidates.csv", logs)
    test = score(locked, prompts[locked], "test")
    api.save(D / "evaluation.json", dict(**value(test), estimated_usd=p.spent))
    print("LOCKED", locked, value(test), "usage", round(p.spent, 5), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--execute", action="store_true")
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with (PRIVATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(a.parse_args().execute)
