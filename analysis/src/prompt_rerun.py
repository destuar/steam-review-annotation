"""Retrospective prompt experiment. Network disabled unless --execute is supplied.
Read study.py and inference.py from this repository’s annotation runs.
"""

import argparse
import copy
import json
import os
import sys
import threading
import time
import random
from concurrent.futures import ThreadPoolExecutor
from human_data import ANNOTATION, ROOT, OUT, human_rows, allocate

sys.path.insert(0, str(ANNOTATION / "runs/experiment-4"))
sys.path.insert(0, str(ANNOTATION / "runs/corpus-m2-v8"))
import study
import inference as api

PRIVATE = ROOT / ".local" / "prompt-rerun"
PUBLIC = OUT / "prompt"
LIMIT = 12.0
lock = threading.Lock()
raw_call = api.call
raw_classify = api.classify


def limited_pool(max_workers):
    return ThreadPoolExecutor(max_workers=min(6, max_workers))


def resume_classify(row, config, prompt, key, signature, journal):
    # Only retry transient failures. Preserve the original request and digest.
    return raw_classify(
        row, {**config, "max_transient_attempts": 14}, prompt, key, signature, journal
    )


def price(u):
    detail = u.get("input_tokens_details", {})
    write = detail.get("cache_write_tokens_details", {})
    return (
        2 * u["input_tokens"]
        + 10 * u["output_tokens"]
        - 1.9 * detail.get("cached_tokens", 0)
        + 0.5 * write.get("ttl_30m_tokens", 0)
        + 3 * write.get("ttl_12h_tokens", 0)
    ) / 1e6


def guarded(body, key, timeout, **kwargs):
    global spent, pending
    req = json.loads(body)
    assert api.URL_HOST == "api.openai.com" and req["model"] == "gpt-6.2-sol"
    assert not req["store"] and req["tools"] == []
    reserve = ((len(body) + 512) * 5 + req["max_output_tokens"] * 10) / 1e6
    with lock:
        if spent + pending + reserve > LIMIT:
            raise RuntimeError("Stop before estimated cost limit")
        pending += reserve
    response = raw_call(body, key, timeout, **kwargs)
    usage = response.get("usage") or {}
    cost = (
        price(usage)
        if usage
        else (0 if response.get("http_status", 0) in (400, 401, 403, 429, 503) else reserve)
    )
    with lock:
        spent += cost
        pending -= reserve
        with (PRIVATE / "cost.jsonl").open("ab") as log:
            log.write(
                api.encoded(
                    dict(
                        digest=api.digest(body),
                        usage=usage,
                        estimated_usd=cost,
                        http_status=response.get("http_status"),
                    )
                )
            )
    if response["outcome"] == "transient":
        time.sleep(random.uniform(1.5, 5))
    # The legacy transport hard-codes 20 as the maximum. Check the 100 arm against
    # its own strictly typed schema, retaining the original API response unchanged.
    fmt = req["text"]["format"]
    if (
        fmt["name"] == "actionability_m2"
        and response.get("status") == "completed"
        and not response.get("refusals")
    ):
        values = fmt["schema"]["properties"]["confidence"]["enum"]
        obj = json.loads(response["output_text"])
        if (
            set(obj) == {"label", "confidence"}
            and type(obj["label"]) is int
            and obj["label"] in (0, 1)
            and type(obj["confidence"]) is int
            and obj["confidence"] in values
        ):
            response.update(outcome="valid", prediction=obj["label"], confidence=obj["confidence"])
        else:
            raise ValueError("Schema violation")
    return response


def anchored(upper):
    task = (
        "Classify this review using the codebook and return its label (1 = useful, 0 = not useful). "
        f"After choosing the label, rate your confidence in that label as an integer between 0 and {upper}, "
        f"where 0 means no confidence at all and {upper} means absolute certainty."
    )
    cfg = copy.deepcopy(ORIGINAL)
    prop = cfg["request"]["text"]["format"]["schema"]["properties"]["confidence"]
    prop["enum"] = list(range(upper + 1))
    prop["description"] = (
        f"Confidence in the chosen label. 0 means no confidence at all and {upper} means "
        "absolute certainty. Use the same scale for either label."
    )
    return task + "\n\n" + (study.REFERENCE / "codebook.md").read_text(), cfg


ORIGINAL = copy.deepcopy(study.CONFIG)
OLD_PROMPT = study.baseline()
OLD_V8 = (ANNOTATION / "runs/experiment-4/versions/v08/prompt.txt").read_text()
BASE, CONFIG = anchored(20)


def main(execute):
    global pending, spent
    rows = human_rows()
    groups = allocate(rows)
    samples = {}
    for name, group in zip(("development", "validation", "test"), "ABC"):
        items = [r for r, g in zip(rows, groups) if g == group]
        samples[name] = (
            [dict(id=r["review_id"], text=r["text"]) for r in items],
            {r["review_id"]: r["useful"] for r in items},
        )
    arms = {
        "original": (OLD_PROMPT, ORIGINAL),
        "scale100": anchored(100),
        "legacy_v8": (OLD_V8, ORIGINAL),
    }
    plan = dict(
        seed=332,
        folds={"A": "development", "B": "validation", "C": "test"},
        data_sha256=api.digest(api.encoded(samples)),
        optimizer=study.OPT,
        strategies=study.STRATEGIES,
        base=BASE,
        config=CONFIG,
        max_versions=15,
        checkpoint="v10: stop unless v8-v10 set a new high",
        selection="earliest maximum unrounded validation useful F1; test once after lock",
        comparisons="fixed M2 task wording vs anchored 20 vs anchored 100; V8 repeat is descriptive",
        controls=arms,
        estimated_cost_ceiling_usd=LIMIT,
    )
    PUBLIC.mkdir(parents=True, exist_ok=True)
    api.save(PUBLIC / "protocol.json", plan)
    print(
        "Roles and useful counts", [(k, sum(v[1].values())) for k, v in samples.items()], flush=True
    )
    if not execute:
        return
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    ledger = PRIVATE / "cost.jsonl"
    spent = (
        sum(
            e["estimated_usd"]
            for e in map(json.loads, ledger.read_bytes().splitlines())
            if e["http_status"] != 503 or e["usage"]
        )
        if ledger.exists()
        else 0
    )
    pending = 0
    key = os.getenv("OPENAI_CORPUS_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key:
        from credential import keychain

        key = keychain()
    api.call = guarded
    api.classify = resume_classify
    study.ThreadPoolExecutor = limited_pool
    study.HERE, study.ROOT, study.OUT = PRIVATE, ROOT, PRIVATE / "versions"
    study.OUT.mkdir(exist_ok=True)
    study.CONFIG = CONFIG

    def score(name, split, prompt, cfg):
        study.CONFIG = cfg
        folder = study.OUT / name
        folder.mkdir(exist_ok=True)
        api.publish(folder / "prompt.txt", prompt.encode())
        signature = api.digest(api.encoded(plan) + api.encoded(cfg) + prompt.encode())
        metrics, records = study.classify(folder, split, prompt, samples[split], key, signature)
        pub = PUBLIC / name
        pub.mkdir(exist_ok=True)
        api.publish(pub / "prompt.txt", prompt.encode())
        api.table(
            pub / f"{split}.csv",
            [{k: r[k] for k in ("id", "gold", "prediction", "confidence")} for r in records],
        )
        return metrics, records

    prompt = BASE
    history, validation, hashes = [], [], set()
    for n in range(1, 16):
        name = f"v{n:02d}"
        if prompt in hashes:
            raise ValueError("Duplicate prompt")
        hashes.add(prompt)
        dev, records = score(name, "development", prompt, CONFIG)
        history.append(
            dict(
                version=name, f1=dev["per_class"]["useful"]["f1"], matrix=dev["confusion"]["counts"]
            )
        )
        errors = study.contrasts(records, samples["development"][0])
        if n == 10:
            val, _ = score(name, "validation", prompt, CONFIG)
        final = n == 15 or (
            n == 10 and study.stop_at_checkpoint(validation + [val["per_class"]["useful"]["f1"]])
        )
        with ThreadPoolExecutor(max_workers=1) as pool:
            if not final:
                req = study.request(n, prompt, history, errors)
                job = pool.submit(study.analyze, study.OUT / name, req, key, len(errors))
            if n != 10:
                val, _ = score(name, "validation", prompt, CONFIG)
            if not final:
                guidance = job.result()
        validation.append(val["per_class"]["useful"]["f1"])
        print(name, "estimated USD", round(spent, 4), flush=True)
        if final:
            break
        assert guidance
        prompt = BASE + "\n## Decision guidance\n\n" + guidance + "\n"

    winner = f"v{1+validation.index(max(validation)):02d}"
    api.save(
        PUBLIC / "selection.json", dict(winner=winner, development=history, validation=validation)
    )
    score(winner, "test", (PUBLIC / winner / "prompt.txt").read_text(), CONFIG)
    if winner != "v01":
        score("v01", "test", BASE, CONFIG)
    for name, (prompt, cfg) in arms.items():
        for split in samples:
            score(name, split, prompt, cfg)
    api.save(
        PUBLIC / "usage.json",
        dict(requests=len(ledger.read_bytes().splitlines()), estimated_usd=spent),
    )
    print("Completed", winner, "estimated USD", round(spent, 4), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--execute", action="store_true", help="Billable requests to the OpenAI Responses API"
    )
    main(ap.parse_args().execute)
