"""Build versioned, pseudonymized review frames from the three supplied Steam files."""
import argparse
import collections
import datetime
import gzip
import hashlib
import html
import json
import re
import unicodedata
from pathlib import Path

BANDS = ["Up to 2 h", "Over 2–12 h", "Over 12–24 h", "Over 24 h", "Missing"]
MARKUP = re.compile(r"\[/?(?:b|i|u|strike|spoiler|h[1-6]|list|olist|quote|code|table|tr|td|th|url|img|p|hr|noparse)(?:=[^\]\r\n]*)?\]", re.I)
WEB_ADDRESS = re.compile(r"(?:https?://|www\.)[^\s<>\[\]]+", re.I)
EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
ACCOUNT = re.compile(r"\b7656119\d{10}\b")

def clean_text(value):
    value = html.unescape(value).replace("\r\n", "\n").replace("\r", "\n")
    value = unicodedata.normalize("NFC", value)
    value = re.sub(r"\[(?:/?(?:list|olist|p|h[1-6])|\*)\]", "\n", value, flags=re.I)
    value = MARKUP.sub("", value)
    value = EMAIL.sub("[email]", WEB_ADDRESS.sub("[link]", value))
    value = ACCOUNT.sub("[account]", value)
    value = "".join(c for c in value if c == "\n" or c == "\t" or unicodedata.category(c) != "Cc")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(line.strip() for line in value.split("\n"))).strip()

def digest(path):
    with path.open("rb") as src:
        h = hashlib.sha256()
        for block in iter(lambda: src.read(1048576), b""): h.update(block)
        return h.hexdigest()

def json_line(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()

def utc_date(timestamp):
    return datetime.datetime.fromtimestamp(timestamp, datetime.timezone.utc).date().isoformat() if timestamp else None

def prepare(source, out, key, name, appid, rows):
    seen, authors, texts = set(), {}, collections.Counter()
    counts, bands = collections.Counter(), [0]*5
    dates = []
    frame_hash = hashlib.sha256()
    frame = out / (key + ".clean.jsonl.gz")
    with frame.open("wb") as dest, gzip.GzipFile(filename="", fileobj=dest, mode="wb", compresslevel=7, mtime=0) as gz:
        for row in rows:
            counts["source_rows"] += 1
            rid = row.get("recommendationid")
            raw = row.get("review")
            if not isinstance(rid, str) or not rid.isdigit(): counts["missing_id"] += 1; continue
            if row.get("language") != "english": counts["other_language_tag"] += 1; continue
            if not isinstance(raw, str) or not (txt := clean_text(raw)): counts["empty_text"] += 1; continue
            if rid in seen: counts["duplicate_id"] += 1; continue
            seen.add(rid)
            author = row.get("author") or {}
            aid = author.get("steamid")
            if aid: authors.setdefault(aid, len(authors)+1)
            minutes = author.get("playtime_at_review")
            if type(minutes) is not int or minutes < 0: minutes = None
            band = 4 if minutes is None else 0 if minutes <= 120 else 1 if minutes <= 720 else 2 if minutes <= 1440 else 3
            group = hashlib.sha256(txt.encode()).hexdigest()
            texts[group] += 1
            date = utc_date(row.get("timestamp_created"))
            if date: dates.append(date)
            counts["symbol_only"] += int(not any(c.isalnum() for c in txt))
            counts["missing_author"] += int(not aid)
            counts["text_normalized"] += int(txt != raw)
            counts["recommended"] += int(row.get("voted_up") is True)
            bands[band] += 1
            record = {"id":f"{appid}-{rid}", "text":txt, "band":band, "playtime_minutes":minutes,
                      "author_group":f"{key}-a{authors[aid]}" if aid else None, "text_group":group,
                      "posted":date, "updated":utc_date(row.get("timestamp_updated")),
                      "recommended":row.get("voted_up"), "language":"english"}
            line = json_line(record)
            frame_hash.update(line)
            gz.write(line)
    return {"key":key,"name":name,"appid":appid,"source":source.name,"source_sha256":digest(source),
            "file":frame.name,"file_sha256":digest(frame),"frame_sha256":frame_hash.hexdigest(),
            "eligible":len(seen),"counts":{k:counts[k] for k in ["source_rows","missing_id","other_language_tag","empty_text","duplicate_id","symbol_only","missing_author","text_normalized","recommended"]},
            "author_groups":len(authors),"repeated_text_rows_beyond_first":sum(n-1 for n in texts.values()),
            "bands":bands,"posted_range":[min(dates),max(dates)] if dates else []}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path,help="Directory containing the three supplied Steam files")
    parser.add_argument("--out",type=Path,default=Path(__file__).resolve().parents[1]/"data")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    sf=args.source/"starfield_english_all.jsonl"
    sts=args.source/"sts2_reviews_english_3.json"
    state=args.source/"starfield_english_all.state.json"
    with sf.open(encoding="utf8") as f:
        a=prepare(sf,args.out,"starfield","Starfield",1716740,(json.loads(line) for line in f if line.strip()))
    b=prepare(sts,args.out,"sts2","Slay the Spire 2",2868840,json.loads(sts.read_text())["reviews"])
    s=json.loads(state.read_text())
    a["collection"]={"state_file":state.name,"sha256":digest(state),**{k:s[k] for k in ["params","pages","saved","done"]}}
    if a["counts"]["source_rows"] != s["saved"]: raise ValueError("Collector count differs from physical records")
    audit={"schema":"review-frame/1","bands":BANDS,"corpora":[a,b],
           "unit":"One Steam recommendation ID within a game. First eligible occurrence retained.",
           "text":"English-tagged, nonempty after HTML entity decoding, NFC normalization, known Steam formatting removal, line cleanup and replacement of web links, email addresses and Steam account IDs. Spelling, sentiment, emoji and symbol-only reviews retained.",
           "privacy":"Account IDs replaced by within-corpus sequential groups. Hardware and developer replies omitted. Review IDs and free text can still be linked to public Steam pages.",
           "duplicates":"Distinct review IDs with the same cleaned text are retained. text_group is a SHA-256 of the exact cleaned text for grouping during model evaluation.",
           "playtime":"Minutes at posting; cutoffs inclusive at 120, 720 and 1440. Missing/invalid values form their own group. Playtime measures exposure, not completion.",
           "coverage":"These are supplied Steam snapshots. English is reviewer-selected. Collection filters, selection into Steam reviewing and edits limit generalization. The three-row STS2 file is a practice frame."}
    (args.out/"cleaning-report.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2)+"\n")
    for c in [a,b]: print(c["name"],c["eligible"],c["counts"],c["bands"])
if __name__=="__main__": main()
