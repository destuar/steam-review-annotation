"""Review classification requests, durable attempt journals and immutable study files."""
import csv
import hashlib
import http.client
import io
import json
import os
import re
import ssl
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

URL_HOST = "api.openai.com"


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


def save(path, value):
    publish(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def table(path, rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    publish(path, buf.getvalue().encode())
