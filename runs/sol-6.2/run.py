"""Run the pre-specified text-only OpenAI condition. No gold file is opened here."""
import argparse
import csv
import getpass
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import ssl
import sys
import time
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent

URL_HOST = "api.openai.com"


KEYCHAIN_SERVICE = b"Steam Review Annotation - OpenAI"
KEYCHAIN_ACCOUNT = b"study-api-key"


def private_key_prompt():
    if not sys.stdin.isatty():
        raise ValueError("Open an interactive Terminal to enter the study key privately.")
    key = getpass.getpass("OpenAI project API key (hidden): ").strip()
    if not key.startswith("sk-") or any(c.isspace() for c in key):
        raise ValueError("Enter the full OpenAI project secret beginning with sk-.")
    return key


def project_key(remember=False):
    """Use an explicit environment key or the study's generic macOS Keychain item."""
    if os.environ.get("OPENAI_API_KEY") and not remember:
        return os.environ["OPENAI_API_KEY"]
    if sys.platform != "darwin":
        if remember:
            raise ValueError("--remember-key requires macOS Keychain.")
        return private_key_prompt()

    import ctypes as c
    security = c.CDLL("/System/Library/Frameworks/Security.framework/Security")
    prefix = [c.c_void_p, c.c_uint32, c.c_char_p, c.c_uint32, c.c_char_p]
    lookup = security.SecKeychainFindGenericPassword
    lookup.argtypes = prefix + [c.POINTER(c.c_uint32), c.POINTER(c.c_void_p), c.c_void_p]
    lookup.restype = c.c_int32
    service, account = KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT
    identity = (None, len(service), service, len(account), account)
    length, secret = c.c_uint32(), c.c_void_p()
    status = lookup(*identity, c.byref(length), c.byref(secret), None)
    if status == 0:
        try:
            return c.string_at(secret, length.value).decode("utf-8")
        finally:
            release = security.SecKeychainItemFreeContent
            release.argtypes = [c.c_void_p, c.c_void_p]
            release(None, secret)
    if status != -25300:  # errSecItemNotFound
        raise ValueError(f"macOS Keychain lookup returned status {status}. Unlock the login keychain or allow the study runner to access the item.")
    if not remember:
        return private_key_prompt()
    key = os.environ.get("OPENAI_API_KEY") or private_key_prompt()
    if not key.startswith("sk-") or any(ch.isspace() for ch in key):
        raise ValueError("Enter a valid project secret.")
    data = key.encode("utf-8")
    add = security.SecKeychainAddGenericPassword
    add.argtypes = prefix + [c.c_uint32, c.c_char_p, c.c_void_p]
    add.restype = c.c_int32
    status = add(*identity, len(data), data, None)
    if status:
        raise ValueError(f"macOS Keychain could not save the study key (status {status}).")
    print("Saved the study key in macOS Keychain.", flush=True)
    return key


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def publish(path, data):
    """Safe to resume after interruption. A different existing artifact is an error."""
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing {path.name} differs from the reconstructed output.")
        return
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with tmp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp, path)
    finally:
        tmp.unlink()


def tls_context():
    context = ssl.create_default_context()
    if sys.platform == "darwin" and not context.get_ca_certs() and Path("/etc/ssl/cert.pem").is_file():
        context.load_verify_locations(cafile="/etc/ssl/cert.pem")
    return context


def call(body, key, timeout, *, archive_response=False):
    conn = http.client.HTTPSConnection(URL_HOST, timeout=timeout, context=tls_context())
    try:
        conn.request("POST", "/v1/responses", body=body, headers={
            "Authorization":"Bearer "+key, "Content-Type":"application/json"})
        response = conn.getresponse()
        status = response.status
        rid = response.getheader("x-request-id")
        raw = response.read()
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            data = {}
        if status != 200:
            code = (data.get("error") or {}).get("code") or "unspecified"
            # Avoid recording server messages, which can quote part of a credential.
            code = str(code) if re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}",str(code)) else "unspecified"
            retryable = (status in (408,409,429) or status >= 500) and code not in {
                "insufficient_quota","billing_hard_limit_reached","usage_limit_reached"}
            return {"outcome":"transient" if retryable else "access_or_request_error",
                    "http_status":status,"error_code":code,"request_id":rid}
        messages = [item for item in data.get("output",[]) if item.get("type") == "message"]
        pieces = [part for msg in messages for part in msg.get("content",[])]
        visible = [p.get("text","") for p in pieces if p.get("type") == "output_text"]
        refusals = [p.get("refusal","") for p in pieces if p.get("type") == "refusal"]
        text = "".join(visible)
        try:
            obj = json.loads(text)
        except ValueError:
            obj = None
        output_format = json.loads(body).get("text", {}).get("format", {})
        with_confidence = output_format.get("name") == "actionability_m2"
        fields = {"label", "confidence"} if with_confidence else {"label"}
        valid = (data.get("status") == "completed" and not refusals and isinstance(obj,dict)
                 and set(obj) == fields and type(obj["label"]) is int and obj["label"] in (0,1))
        if valid and with_confidence:
            valid = type(obj["confidence"]) is int and 0 <= obj["confidence"] <= 20
        return {"outcome":"valid" if valid else "invalid","prediction":obj["label"] if valid else None,
                **({"confidence": obj["confidence"] if valid else None} if with_confidence else {}),
                **({"raw_response":raw.decode("utf-8")} if archive_response else {}),
                "http_status":status,"request_id":rid,"response_id":data.get("id"),
                "model":data.get("model"),"service_tier":data.get("service_tier"),"provider_created_at":data.get("created_at"),
                "status":data.get("status"),"incomplete_details":data.get("incomplete_details"),
                "output_text":text,"refusals":refusals,"usage":data.get("usage")}
    except ssl.SSLCertVerificationError:
        return {"outcome":"local_tls_setup","error_code":"SSLCertVerificationError"}
    except (OSError,http.client.HTTPException) as exc:
        return {"outcome":"transient","error_code":type(exc).__name__}
    finally:
        conn.close()


def classify(row, config, prompt, key, signature, journal):
    body = encoded({**config["request"], "instructions":prompt, "input":row["text"]})
    review_id = row["id"]
    prior = []
    for path in sorted(journal.glob(review_id+".*.json")):
        event=json.loads(path.read_bytes())
        if event["request_sha256"] != digest(body) or event["protocol_sha256"] != signature:
            raise ValueError("Prior attempt used different inputs or settings.")
        if event["outcome"] == "started":
            raise ValueError(f"Unconfirmed in-flight attempt for {review_id}. Inspect the journal before any retry.")
        prior.append(event)
    terminal = {"valid","invalid"}
    if prior and prior[-1]["outcome"] in terminal:
        return prior
    transient_count = sum(e["outcome"]=="transient" and e.get("error_code")!="SSLCertVerificationError" for e in prior)
    limit = config["max_transient_attempts"]
    while transient_count < limit:
        attempt = len(prior)+1
        path = journal/f"{review_id}.{attempt:04d}.json"
        event = {"id":review_id,"attempt":attempt,"started_utc":now(),"request_sha256":digest(body),
                 "protocol_sha256":signature,"outcome":"started"}
        with path.open("xb") as f:
            f.write(encoded(event))
            f.flush()
            os.fsync(f.fileno())
        result = call(body,key,config["timeout_seconds"], archive_response=config.get("archive_response",False))
        model = result.get("model") or ""
        if result["outcome"] in terminal and model != config["request"]["model"] and not model.startswith(config["request"]["model"]+"-"):
            result["outcome"] = "unexpected_model"
        event.update(result,finished_utc=now())
        tmp = path.with_suffix(".tmp")
        with tmp.open("wb") as f:
            f.write(encoded(event))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
        prior.append(event)
        if event["outcome"] in terminal:
            return prior
        if event["outcome"] != "transient":
            raise ValueError(f"Stopped at {review_id}: {event.get('http_status')} {event.get('error_code',event['outcome'])}.")
        transient_count += 1
        if transient_count < limit:
            time.sleep(2**transient_count)
    raise ValueError(f"Transport/rate-limit attempts exhausted for {review_id}.")


def main(run_dir=HERE, inputs_path=HERE/"inputs.jsonl", key=None, remember=False):
    journal = HERE.parents[1] / ".local" / (run_dir.name+"-attempts")
    config_bytes=(run_dir/"config.json").read_bytes()
    config=json.loads(config_bytes)
    inputs=inputs_path.read_bytes()
    prompt=(run_dir/"prompt.txt").read_bytes()
    if digest(inputs)!=config["inputs_sha256"] or digest(prompt)!=config["prompt_sha256"]:
        raise ValueError("The inputs or prompt differ from the frozen hashes.")
    rows=[json.loads(s) for s in inputs.splitlines()]
    if (len(rows)!=config["n"] or len({r["id"] for r in rows})!=len(rows)
            or any(set(r)!={"id","text"} or not re.fullmatch(r"[0-9]+-[0-9]+",r["id"]) for r in rows)):
        raise ValueError("Unexpected input IDs or fields.")
    if config["endpoint"]!="https://api.openai.com/v1/responses" or config["request"]["model"]!="gpt-6.2-sol":
        raise ValueError("Unexpected provider or model.")
    key=key or project_key(remember)
    if not key.startswith("sk-") or any(c.isspace() for c in key):
        raise ValueError("Enter the complete secret API key beginning with sk-. A tracking ID cannot authenticate.")
    journal.mkdir(mode=0o700,parents=True,exist_ok=True)
    history=[]
    pred_buffer=io.StringIO(newline="")
    writer=csv.writer(pred_buffer,lineterminator="\n")
    writer.writerow(["id","prediction"])
    for row in rows:
        events=classify(row,config,prompt.decode(),key,digest(config_bytes),journal)
        history.extend(events)
        last=events[-1]
        writer.writerow([row["id"],last["prediction"]])
    publish(run_dir/"attempts.jsonl",b"".join(encoded(e) for e in history))
    publish(run_dir/"predictions.csv",pred_buffer.getvalue().encode())
    print(f"Locked predictions for {len(rows)} reviews.",flush=True)


if __name__=="__main__":
    versions = ["v1"] + sorted((p.parent.name.split("-")[-1] for p in HERE.parent.glob("sol-6.2-v[0-9]*/config.json")
                                if p.parent.name.split("-")[-1][1:].isdigit()), key=lambda v: int(v[1:]))
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--version", choices=versions, default="v1")
    args.add_argument("--remember-key", action="store_true", help="Save the study key to macOS Keychain on first use.")
    options = args.parse_args()
    version = options.version
    run_dir = HERE if version == "v1" else HERE.with_name("sol-6.2-"+version)
    try:
        main(run_dir, remember=options.remember_key)
    except (ValueError,OSError) as e:
        diagnostic = HERE.parents[1] / ".local" / (run_dir.name+"-status.txt")
        diagnostic.parent.mkdir(parents=True,exist_ok=True)
        diagnostic.write_text(now()+" "+str(e)+"\n")
        print(str(e),file=sys.stderr)
        sys.exit(1)
