"""Serve one local coordinator or rater from a Git checkout. Python 3.9+."""
import argparse
import base64
import gzip
import hashlib
import json
import os
import tempfile
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
STUDIES = ROOT / "studies"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def atomic_json(path, value, immutable=False):
    """Expose only complete files. Identical retries are safe, even across processes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(json_bytes(value))
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        if immutable:
            try:
                os.link(tmp, path)
            except FileExistsError:
                if read_json(path) != value:
                    raise ValueError(f"A different {path.name} already exists. The original was preserved.")
        else:
            os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def round_dir(study_id, phase):
    if str(uuid.UUID(study_id)) != study_id or phase not in ("pilot", "main"):
        raise ValueError("Invalid study ID or round.")
    return STUDIES / study_id / phase


def current():
    pointer = STUDIES / "active.json"
    if not pointer.exists():
        return None
    p = read_json(pointer)
    return read_json(round_dir(p["study"], p["phase"]) / "protocol.json"), p["phase"]


def check_final(study, phase, slot, value):
    r = study["rounds"][phase]
    expected = {"type":"rwb-return-v1", "study":study["id"], "phase":phase, "slot":slot,
                "token":r["tokens"][slot], "version":r["version"]}
    if not isinstance(value,dict) or any(value.get(k) != v for k,v in expected.items()) or not value.get("submitted"):
        raise ValueError("The final return must match the frozen assignment and rater.")
    answers = value["answers"]
    expected_ids = {u["id"] for u in study["draw"][phase]}
    if len(answers) != len(expected_ids) or {a["id"] for a in answers} != expected_ids:
        raise ValueError("Exactly one rating per assigned review is required.")
    for a in answers:
        if (type(a["label"]) is not int or a["label"] not in (0,1) or
            type(a["flag"]) is not bool or not isinstance(a["note"],str) or len(a["note"]) > 4000 or not a.get("time")):
            raise ValueError("Invalid rating.")


def release(study, phase):
    """Save the design before human ratings are collected for this round."""
    folder = round_dir(study["id"], phase)
    path = folder / "protocol.json"
    if study["type"] != "rwb-study-v1" or len(study["plan"]["names"]) != 3:
        raise ValueError("Release a frozen three-rater study.")
    r = study["rounds"][phase]
    if len(set(r["tokens"])) != 3 or len(study["draw"][phase]) != study["plan"][phase] or not study["draw"][phase]:
        raise ValueError("The assignment is incomplete.")
    if path.exists():
        old = read_json(path)
        for k in ("frameFingerprint","plan","draw"):
            if study[k] != old[k]:
                raise ValueError("A different sampling plan is frozen at this path.")
        for k in ("book","tokens","version","frozen"):
            if r[k] != old["rounds"][phase][k]:
                raise ValueError("A different protocol is frozen at this path.")
    else:
        if any(r["returns"]) or r["decisions"]:
            raise ValueError("Release the round before importing any ratings for it.")
        atomic_json(path, study, immutable=True)
    atomic_json(STUDIES / "active.json", {"study":study["id"],"phase":phase})
    return str(path.relative_to(ROOT))


def data_tag(name, obj):
    safe = json.dumps(obj,ensure_ascii=False).replace("<",r"\u003c")
    return f'<script id="{name}" type="application/json">{safe}</script>'


def asset(name):
    return (ROOT / "web" / name).read_text(encoding="utf-8")


def page(tags, script):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width, initial-scale=1"><title>Review Workbench</title><link rel="icon" href="data:,">'
            '<style>'+asset("style.css")+'</style></head><body><div id="app"></div>'
            '<div id="toast" class="toast" role="status"></div><dialog id="dialog"></dialog>'+tags+
            '<script>'+asset("core.js")+'\n'+asset("common.js")+'\n'+asset(script)+'</script></body></html>')


def coordinator_page():
    data = ROOT / "data"
    with gzip.open(data/"sts2.clean.jsonl.gz","rt",encoding="utf-8") as f:
        practice = [json.loads(line) for line in f]
    core = base64.b64encode(asset("core.js").encode()).decode()
    return page(data_tag("checkout-id",hashlib.sha256(str(ROOT).encode()).hexdigest()) + data_tag("audit",read_json(data/"cleaning-report.json")) + data_tag("practice",practice) +
                f'<script id="core-source" type="application/octet-stream">{core}</script>', "app.js")


def rater_page(study, phase, slot):
    r = study["rounds"][phase]
    packet = {"study":study["id"],"phase":phase,"slot":slot,"name":study["plan"]["names"][slot],
              "title":study["plan"]["title"],"version":r["version"],"book":r["book"],"token":r["tokens"][slot],
              "orderSeed":f'{study["plan"]["seed"]}|order|{phase}|{slot}',
              "units":[{"id":u["id"],"text":u["text"]} for u in study["draw"][phase]]}
    final = round_dir(study["id"],phase) / "returns" / f"rater-{slot+1}.json"
    if final.exists():
        previous = read_json(final)
        check_final(study,phase,slot,previous)
        packet["previous"] = previous
    return page(data_tag("assignment-data",packet),"packet.js")


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type="application/json"):
        if not isinstance(body,bytes):
            body = body.encode() if isinstance(body,str) else json_bytes(body)
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.end_headers()
        self.wfile.write(body)

    def host_allowed(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.host_allowed():
            return self.reply(403,{"error":"Use the printed localhost URL."})
        path = urlsplit(self.path).path
        slot = self.server.slot
        try:
            if path == "/":
                html = coordinator_page() if slot is None else rater_page(*self.server.assignment,slot)
                return self.reply(200,html,"text/html; charset=utf-8")
            if slot is None:
                if path == "/api/protocol":
                    active = current()
                    return self.reply(200,active[0] if active else b"null")
                if path == "/data/starfield.clean.jsonl.gz":
                    return self.reply(200,(ROOT/"data"/"starfield.clean.jsonl.gz").read_bytes(),"application/gzip")
        except (KeyError,ValueError,OSError,TypeError) as exc:
            return self.reply(400,{"error":str(exc)})
        self.reply(404,{"error":"Unknown endpoint."})

    def do_POST(self):
        if not self.host_allowed() or self.headers.get("Origin") != "http://" + self.headers["Host"]:
            return self.reply(403,{"error":"Open the app on this localhost server."})
        try:
            length = int(self.headers.get("Content-Length",0))
            if not 0 < length <= 512*1024*1024 or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a JSON request body.")
            req = json.loads(self.rfile.read(length))
            with self.server.write_lock:
                return self.handle_action(req)
        except (KeyError,TypeError,IndexError,ValueError,OSError) as exc:
            self.reply(400,{"error":str(exc)})

    def handle_action(self, req):
        slot = self.server.slot
        if slot is not None and self.path == "/api/final":
            study,phase = self.server.assignment
            check_final(study,phase,slot,req)
            dest = round_dir(study["id"],phase)/"returns"/f"rater-{slot+1}.json"
            atomic_json(dest,req,immutable=True)
            return self.reply(200,{"path":dest.relative_to(ROOT).as_posix()})
        if slot is None and self.path == "/api/release":
            return self.reply(200,{"path":release(req["study"],req["phase"])})
        if slot is None and self.path == "/api/returns":
            folder = round_dir(req["study"],req["phase"])
            if not (folder/"protocol.json").is_file():
                raise ValueError("Release this round to the checkout first.")
            files = [folder/"returns"/f"rater-{i}.json" for i in (1,2,3)]
            return self.reply(200,[read_json(p) for p in files if p.is_file()])
        self.reply(404,{"error":"Unknown action for this role."})


def rater_slot(value, names):
    if value in ("1", "2", "3"):
        return int(value) - 1
    for slot, name in enumerate(names):
        if value.strip().casefold() == name.strip().casefold():
            return slot
    raise ValueError("Unknown rater. Choose one of: " + ", ".join(names))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rater", metavar="NAME", help="Open your assignment by roster name (e.g. diego, chen, ninja). Omit for the coordinator.")
    parser.add_argument("--port",type=int,help="Default is 8000 for the coordinator and 8001–8003 for raters.")
    args = parser.parse_args()
    assignment = current() if args.rater is not None else None
    if args.rater is not None and not assignment:
        parser.exit(1,"No released study. Pull the coordinator’s release, then restart.\n")
    slot = None
    role = "Coordinator"
    if assignment:
        study, phase = assignment
        names = study["plan"]["names"]
        try:
            slot = rater_slot(args.rater, names)
        except ValueError as exc:
            parser.error(str(exc))
        role = f"{names[slot]} · {phase} round"
    port = args.port if args.port is not None else (8000 if slot is None else 8001 + slot)
    with ThreadingHTTPServer(("127.0.0.1",port), Handler) as server:
        server.slot = slot
        server.assignment = assignment
        server.write_lock = Lock()
        print(f"{role}   http://127.0.0.1:{server.server_port}/",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
