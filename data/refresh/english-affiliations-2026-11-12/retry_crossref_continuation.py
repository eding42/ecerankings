#!/usr/bin/env python3
"""Sequential, append-only retries for prior Crossref 429 outcomes."""
import datetime as dt
import email.utils
import hashlib
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request

OUT = pathlib.Path(__file__).resolve().parent
INDEX = OUT / "crossref-index.jsonl"
LEDGER = OUT / "continuation-crossref-retries.jsonl"
MIN_GAP = 2.0

def norm(s):
    import unicodedata
    return " ".join(unicodedata.normalize("NFKC", s or "").casefold().split())

old = [json.loads(x) for x in INDEX.open()]
papers = {p["openalex_id"]: p for p in (json.loads(x) for x in (OUT / "papers.jsonl").open())}
done = {json.loads(x)["doi"] for x in LEDGER.open() if json.loads(x).get("http") == 200} if LEDGER.exists() else set()
queue = []
seen = set()
for row in old:
    if row.get("http") != 429:
        continue
    doi = row["doi"]
    if doi not in done and doi not in seen:
        seen.add(doi)
        queue.append((doi, papers[row["openalex_id"]]))

print(f"retry queue={len(queue)} prior successful/attempted={len(done)}", flush=True)
delay = MIN_GAP
for i, (doi, paper) in enumerate(queue, 1):
    if i > 1:
        time.sleep(delay)
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="") + "?mailto=" + urllib.parse.quote(os.environ.get("CROSSREF_MAILTO", "mailto@example.com"))
    rec = {"doi": doi, "openalex_id": paper["openalex_id"], "attempted_at": dt.datetime.now(dt.timezone.utc).isoformat(), "attempt": 1 + sum(1 for line in LEDGER.open() if json.loads(line).get("doi") == doi) if LEDGER.exists() else 1}
    retry_after = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ECERankings affiliation research (mailto:mailto@example.com)", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=40) as resp:
            status = resp.status
            msg = (json.loads(resp.read()).get("message") or {})
        authors = msg.get("author") or []
        wanted = [a.get("name") or a.get("author_name") or "" for a in paper["authors"]]
        names = [str(a.get("given", "") + " " + a.get("family", "")).strip() for a in authors]
        aligned = len(names) == len(wanted) and all(norm(a) == norm(b) for a, b in zip(names, wanted))
        exact = []
        slots = 0
        for j, a in enumerate(authors):
            aff = [x.get("name") for x in (a.get("affiliation") or []) if x.get("name")]
            if aligned and aff:
                slots += 1
                exact.append({"index": j, "name": names[j], "affiliations": aff})
        rec.update({"http": status, "title": (msg.get("title") or [None])[0], "author_count": len(authors), "byline_aligned": aligned, "affiliation_slot_count": slots, "exact_aligned_authors": exact, "crossref_work_url": msg.get("URL")})
    except urllib.error.HTTPError as e:
        rec.update({"http": e.code, "status": "http_error"})
        retry_after = e.headers.get("Retry-After")
        if retry_after:
            try:
                wait = float(retry_after)
            except ValueError:
                when = email.utils.parsedate_to_datetime(retry_after)
                wait = max(0.0, (when - dt.datetime.now(dt.timezone.utc)).total_seconds())
            rec["retry_after_seconds"] = wait
            delay = max(delay * 2, wait, MIN_GAP)
        else:
            delay = max(delay * 2, 30.0)
        rec["next_request_delay_seconds"] = delay
        print(f"throttled at {i}/{len(queue)}; recorded 429, backing off {delay:.1f}s", flush=True)
    except Exception as e:
        rec.update({"status": "request_error", "reason": type(e).__name__})
        delay = max(delay, MIN_GAP)
    with LEDGER.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
    if i % 50 == 0 or i == len(queue):
        print(f"{i}/{len(queue)} http={rec.get('http')} aligned={rec.get('byline_aligned')} aff_slots={rec.get('affiliation_slot_count', 0)} delay={delay:.1f}s", flush=True)
