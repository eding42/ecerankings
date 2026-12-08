#!/usr/bin/env python3
"""Stage Interspeech (ISCA Archive) works in the existing works.jsonl envelope.

Membership, titles, bylines and DOIs come from the ISCA Archive (the publisher):
the edition's index page lists every paper, and each paper page carries the DOI.
Affiliations come only from the final publisher PDF's first page, read by
`pdf_affiliations.extract` against the publisher byline. Nothing is credited
unless every byline author is anchored (confidence "high"); everything else goes
to a review queue.

Stages (each resumable, all output under --stage-root, never the live cache):
  membership  index page + one page per paper -> membership.jsonl
  pdf         download PDFs, save first-page text, extract affiliations
  build       <stage-root>/cache/interspeech/<year>/works.jsonl + review queue
  verify-prep / verify-apply   image review of the queue (see verify-pdf-affiliations)
  compare     diff a built year against an existing works.jsonl (calibration)

    python3 pipeline/harvest_isca.py --year 2007 --stage all
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_affiliations  # noqa: E402
import pdf_verify  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STAGE_ROOT = ROOT / ".tmp" / "isca-harvest"
BASE = "https://www.isca-archive.org"
USER_AGENT = "proceedings-harvest/1.0"
WORKERS = 4
MIN_INTERVAL = 0.15  # seconds between requests per worker, to stay polite


class HarvestError(Exception):
    pass


def fetch(url, attempts=5, binary=False):
    last = None
    for n in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read()
            time.sleep(MIN_INTERVAL)
            return body if binary else body.decode("utf8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410):
                raise HarvestError(f"HTTP {exc.code} {url}")
            last = exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last = exc
        time.sleep(2 ** n)
    raise HarvestError(f"{url}: {last}")


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def append_jsonl(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8")
    os.replace(tmp, path)


class Edition:
    def __init__(self, year, stage_root):
        self.year = year
        self.dir = stage_root / "interspeech" / str(year)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.dir / "index.html"
        self.pages_path = self.dir / "pages.jsonl"
        self.members_path = self.dir / "membership.jsonl"
        self.fetch_path = self.dir / "pdf-fetch.jsonl"
        self.text_dir = self.dir / "text"
        self.pdf_dir = self.dir / "pdf"
        self.pdf_extract_path = self.dir / "pdf-extract.jsonl"
        self.pdf_verify_path = self.dir / "pdf-verify.jsonl"
        self.build_dir = stage_root / "cache" / "interspeech" / str(year)
        self.url = f"{BASE}/interspeech_{year}"

    def included(self):
        """Members in the shape pdf_verify expects."""
        return [{**m, "paper_key": m["key"], "membership_id": m["key"]} for m in read_jsonl(self.members_path)]


def parse_index(body):
    """The index page embeds the full list: [authors, title, key, keywords]."""
    m = re.search(r"data:\s*(\[\[.*?\]\]),\s*stateSave", body, re.S)
    if m:
        rows = ast.literal_eval(m.group(1))
    else:  # newer editions list papers as static markup
        rows = [(a, t, k, "") for k, t, a in re.findall(
            r'<a class="w3-text" href="([^"/]+_interspeech)\.html">\s*<p>\s*<span>(.*?)</span>\s*<br>\s*'
            r'<span[^>]*>\s*(.*?)\s*</span>', body, re.S)]
        if not rows:
            raise HarvestError("index page has no paper table")
    out = []
    for authors, title, key, _kw in rows:
        out.append({"key": key, "title": html.unescape(title).strip(),
                    "authors": [a.strip() for a in html.unescape(authors).split(",") if a.strip()]})
    return out


def keynote_keys(body):
    """Paper keys listed under the index page's keynote heading."""
    section = re.search(r'<h4 class="w3-center">Keynote.*?(?=<h4 class="w3-center">|\Z)', body, re.S)
    return set(re.findall(r'href="([^"/]+_interspeech)\.html"', section.group(0))) if section else set()


def parse_paper_page(body):
    doi = re.search(r"doi\s*=\s*\{([^}]+)\}", body)
    authors = re.search(r"author\s*=\s*\{(.+?)\},?\n", body)
    title = re.search(r"title\s*=\s*\{\{(.+?)\}\}", body)
    if not doi:
        # Keynotes, session introductions and Show & Tell abstracts carry no DOI.
        return {"doi": None, "authors": None, "title": None}
    return {"doi": doi.group(1).strip().lower(),
            "authors": [a.strip() for a in html.unescape(authors.group(1)).split(" and ") if a.strip()] if authors else None,
            "title": html.unescape(title.group(1)).strip() if title else None}


def stage_membership(ed, include_no_doi=False):
    if not ed.index_path.exists():
        ed.index_path.write_text(fetch(f"{ed.url}/index.html"), encoding="utf8")
    papers = parse_index(ed.index_path.read_text(encoding="utf8"))
    if len({p["key"] for p in papers}) != len(papers):
        raise HarvestError("duplicate paper keys on index page")
    done = {r["key"]: r for r in read_jsonl(ed.pages_path) if r.get("status") == "ok"}
    todo = [p for p in papers if p["key"] not in done]

    def work(p):
        try:
            page = parse_paper_page(fetch(f"{ed.url}/{p['key']}.html"))
            return {"key": p["key"], "status": "ok", **page}
        except HarvestError as exc:
            return {"key": p["key"], "status": "error", "error": str(exc)[:200]}

    errors = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for n, row in enumerate(pool.map(work, todo), 1):
            append_jsonl(ed.pages_path, row)
            if row["status"] == "ok":
                done[row["key"]] = row
            else:
                errors += 1
            if n % 250 == 0:
                print(f"  [{ed.year}] pages {n}/{len(todo)}", flush=True)
    members, excluded = [], []
    keynotes = keynote_keys(ed.index_path.read_text(encoding="utf8"))
    for p in papers:
        page = done.get(p["key"])
        if not page:
            continue
        if not page["doi"] and (not include_no_doi or p["key"] in keynotes):
            excluded.append({"key": p["key"], "title": p["title"], "authors": p["authors"], "reason": "no DOI on archive page (keynote, session introduction or Show & Tell abstract)"})
            continue
        authors = page["authors"] or p["authors"]
        members.append({"key": p["key"], "doi": page["doi"], "title": p["title"],
                        "authors": authors, "index_authors": p["authors"],
                        "pdf_url": f"{ed.url}/{p['key']}.pdf"})
    write_jsonl(ed.members_path, members)
    write_jsonl(ed.dir / "excluded.jsonl", excluded)
    print(f"  [{ed.year}] membership: index={len(papers)} members={len(members)} excluded_no_doi={len(excluded)} page_errors={errors}")
    if errors:
        raise HarvestError(f"{errors} paper pages failed; re-run to retry")
    return members


def stage_pdf(ed, keep_pdfs=False):
    members = read_jsonl(ed.members_path)
    if not members:
        raise HarvestError("run the membership stage first")
    ed.text_dir.mkdir(exist_ok=True)
    ed.pdf_dir.mkdir(exist_ok=True)
    done = {r["key"] for r in read_jsonl(ed.fetch_path) if r.get("status") == "ok"}
    todo = [m for m in members if m["key"] not in done or not (ed.text_dir / f"{m['key']}.txt").exists()]

    def work(m):
        try:
            body = fetch(m["pdf_url"], binary=True)
            pdf = ed.pdf_dir / f"{m['key']}.pdf"
            pdf.write_bytes(body)
            text = pdf_affiliations.first_page_text(pdf)
            (ed.text_dir / f"{m['key']}.txt").write_text(text, encoding="utf8")
            if not keep_pdfs:
                pdf.unlink()
            return {"key": m["key"], "status": "ok", "pdf_sha256": hashlib.sha256(body).hexdigest(),
                    "pdf_bytes": len(body), "text_sha256": hashlib.sha256(text.encode("utf8")).hexdigest()}
        except (HarvestError, OSError, Exception) as exc:  # noqa: BLE001 - any failure is a failure row
            return {"key": m["key"], "status": "error", "error": str(exc)[:200]}

    errors = 0
    start = time.monotonic()
    with ThreadPoolExecutor(WORKERS) as pool:
        for n, row in enumerate(pool.map(work, todo), 1):
            append_jsonl(ed.fetch_path, row)
            errors += row["status"] != "ok"
            if n % 100 == 0:
                print(f"  [{ed.year}] PDFs {n}/{len(todo)} ({time.monotonic() - start:.0f}s) errors={errors}", flush=True)
    print(f"  [{ed.year}] pdf: fetched={len(todo) - errors} errors={errors}")
    return errors


def lift_marks(text):
    """Move an affiliation mark that pdftotext put on the line *below* its text to the front of it."""
    out = []
    for line in text.split("\n"):
        mark = line.strip()
        if (re.fullmatch(r"\d{1,2}", mark) and out and re.search(r"[A-Za-z]{3}", out[-1])
                and "@" not in out[-1] and not re.match(r"\s*[\d*†]", out[-1])):
            prev = out.pop()
            out.append(f"{mark} {prev.strip()}".rjust(len(prev)))
        else:
            out.append(line)
    return "\n".join(out)


def extract(text, authors):
    result = pdf_affiliations.extract(text, authors)
    if result["confidence"] != "high":
        retry = pdf_affiliations.extract(lift_marks(text), authors)
        if retry["confidence"] == "high":
            return retry
    return result


def stage_build(ed):
    members = read_jsonl(ed.members_path)
    fetched = {r["key"]: r for r in read_jsonl(ed.fetch_path) if r.get("status") == "ok"}
    # round2: a later review of risky and sampled "high" extractions, kept apart so it cannot stale round 1.
    verified = {r["paper_key"]: r for path in (ed.pdf_verify_path, ed.dir / "round2" / "pdf-verify.jsonl",
                                       ed.dir / "round3" / "pdf-verify.jsonl")
                for r in read_jsonl(path)}
    rows, review, extracts = [], [], []
    counts = {"papers": len(members), "high": 0, "partial": 0, "none": 0, "no_text": 0, "image_verified": 0}
    for m in members:
        tpath = ed.text_dir / f"{m['key']}.txt"
        if m["key"] not in fetched or not tpath.exists():
            counts["no_text"] += 1
            result = {"confidence": "none", "affiliations": [[] for _ in m["authors"]], "reason": "pdf not fetched"}
        else:
            result = extract(tpath.read_text(encoding="utf8"), m["authors"])
        counts[result["confidence"]] += 1
        extracts.append({"paper_key": m["key"], "confidence": result["confidence"],
                         "affiliations": result["affiliations"]})
        credited = result["confidence"] == "high"
        affiliations = result["affiliations"]
        check = verified.get(m["key"])
        if check and check["image_ok"] and not check["source_discrepancy"]:
            # The page image outranks the text parser; unreadable slots stay empty.
            affiliations = [a["page_affiliations"] for a in check["authors"]]
            credited = True
            counts["image_verified"] += 1
        rows.append({
            "id": f"interspeech:{ed.year}:{m['key']}", "doi": m["doi"], "title": m["title"],
            "publication_year": ed.year, "type": "proceedings-article", "source": "isca",
            "authorships": [{"author_id": f"isca:name:{a}", "author_name": a, "institutions": [],
                             "raw_affiliations": affiliations[i] if credited else []}
                            for i, a in enumerate(m["authors"])]})
        if not credited:
            review.append({"key": m["key"], "doi": m["doi"], "title": m["title"], "authors": m["authors"],
                           "confidence": result["confidence"], "reason": result.get("reason"),
                           "extracted": result["affiliations"], "pdf_url": m["pdf_url"]})
    write_jsonl(ed.build_dir / "works.jsonl", rows)
    write_jsonl(ed.dir / "pdf-review.jsonl", review)
    write_jsonl(ed.pdf_extract_path, extracts)
    sha = hashlib.sha256((ed.build_dir / "works.jsonl").read_bytes()).hexdigest()
    counts["works_sha256"] = sha
    (ed.dir / "build-summary.json").write_text(json.dumps(counts, indent=1), encoding="utf8")
    print(f"  [{ed.year}] build: {json.dumps(counts)}")
    return counts


def norm_name(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s)
    return re.sub(r"[^a-z]", "", "".join(c for c in s if not unicodedata.combining(c)).lower())


def stage_compare(ed, reference):
    """Calibration against an existing works.jsonl: membership by DOI, then per-author affiliations."""
    ours = {r["doi"]: r for r in read_jsonl(ed.build_dir / "works.jsonl")}
    ref = {r["doi"]: r for r in read_jsonl(reference)}
    both = ours.keys() & ref.keys()
    same_aff = diff_aff = missing = 0
    examples = []
    for doi in sorted(both):
        r_auth = {norm_name(a["author_name"]): a for a in ref[doi]["authorships"]}
        for a in ours[doi]["authorships"]:
            b = r_auth.get(norm_name(a["author_name"]))
            if b is None:
                missing += 1
                continue
            if a["raw_affiliations"] and sorted(a["raw_affiliations"]) == sorted(b["raw_affiliations"]):
                same_aff += 1
            elif a["raw_affiliations"]:
                diff_aff += 1
                if len(examples) < 8:
                    examples.append({"doi": doi, "author": a["author_name"], "new": a["raw_affiliations"],
                                     "old": b["raw_affiliations"]})
    out = {"ours": len(ours), "reference": len(ref), "in_both": len(both),
           "only_ours": sorted(ours.keys() - ref.keys())[:10], "only_reference": sorted(ref.keys() - ours.keys())[:10],
           "author_affiliation_same": same_aff, "author_affiliation_different": diff_aff,
           "authors_not_matched_by_name": missing, "examples": examples}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--stage", default="all", choices=("membership", "pdf", "build", "compare", "all",
                                                       "verify-prep", "verify-apply"))
    ap.add_argument("--verify-sample", type=int, default=0, help="high-confidence papers to image-check too")
    ap.add_argument("--verify-limit", type=int, help="only the first N tasks (pilots)")
    ap.add_argument("--stage-root", type=Path, default=DEFAULT_STAGE_ROOT)
    ap.add_argument("--include-no-doi", action="store_true",
                    help="keep papers whose archive page has no DOI (2008 has ordinary papers without one)")
    ap.add_argument("--keep-pdfs", action="store_true")
    ap.add_argument("--reference", type=Path, help="existing works.jsonl for the compare stage")
    args = ap.parse_args()
    ed = Edition(args.year, args.stage_root)
    try:
        if args.stage in ("membership", "all"):
            stage_membership(ed, args.include_no_doi)
        if args.stage in ("pdf", "all"):
            stage_pdf(ed, args.keep_pdfs)
        if args.stage in ("build", "all"):
            stage_build(ed)
        if args.stage == "compare" or (args.stage == "all" and args.reference):
            stage_compare(ed, args.reference or ROOT / "cache" / "interspeech" / str(args.year) / "works.jsonl")
        if args.stage == "verify-prep":
            print(dict(pdf_verify.prep(ed, [], args.verify_sample, download=lambda url: fetch(url, binary=True),
                                       limit=args.verify_limit)))
        if args.stage == "verify-apply":
            print(dict(pdf_verify.apply(ed)[0]))
    except HarvestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
