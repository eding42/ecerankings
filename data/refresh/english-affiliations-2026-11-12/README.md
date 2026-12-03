# English venues affiliation evidence discovery

Scope: eight staged venues, 2016–2025, read from `data/refresh/english-venues-2026-11-12/cache/`. No source cache, live affiliation map, registry, or site data was modified.

## Reproduce

- `python3 discover.py` queries the OpenAlex work IDs already in staging, saves raw response batches under `openalex/`, and writes one row per staged paper and per authorship slot to `papers.jsonl`.
- `python3 unpaywall.py` discovers public OA repositories and publisher full-text locations for papers with unresolved author slots. Per-DOI trimmed responses are under `unpaywall/`; the complete status ledger is `unpaywall-index.jsonl`.
- `python3 fetch_pdfs.py` retrieves direct OA PDF links, records every attempt in `pdf-fetch.jsonl`, and stores successful PDFs with SHA-256 names in `publications/`.
- `python3 crossref.py` retrieves DOI metadata. Crossref may throttle requests; HTTP 429 rows are explicit and can be retried later. Only exact ordered name matches are associated with staged author slots.
- `python3 assemble.py` joins the lookup ledgers into `papers.jsonl` with per-paper DOI/provenance, per-author evidence/failure status, and updated `summary.json`.
- `python3 extract_pdfs.py` uses `pipeline/pdf_affiliations.py` and requires the system `pdftotext` executable. This machine lacked `pdftotext`, so extraction produced explicit environment errors. Install Poppler's `pdftotext` and rerun to create drafts. Do not treat parser output as image-verified evidence.

`summary.json`, `pdf-fetch.jsonl`, `pdf-image-review-prep.jsonl`, `downloaded-pdfs.json`, and `pdf-extraction-drafts.jsonl` are durable checkpoints. Re-runs are safe; API raw caches and file hashes are retained.

## Evidence boundaries

- Existing institution IDs in staging and OpenAlex's work-authorship institution joins are paper-specific evidence.
- OpenAlex `raw_affiliation_strings` without resolved institutions are retained as raw evidence, not mapped.
- Unpaywall and OpenAlex location records identify public full-text candidates. A URL response is not proof that a PDF contains a usable author affiliation.
- PDF parser drafts are not image verified. No PDF result was applied to the staged cache or affiliation map.
- No author profile, current biography, or other non-paper-specific affiliation was used.
- Staged author lists are OpenAlex authorships and were not independently reconciled against publisher bylines in this task.


## Continuation checkpoint (2026-11-12)

See `continuation-report.md` and `continuation-summary.json` for additional repository-page discovery, the small sequential Crossref retry batch, explicit HTTP/access outcomes, and remaining work. Supplemental attempt ledgers preserve every observed outcome: `continuation-crossref-retries.jsonl`, `oa-landing-pages.jsonl`, and `continuation-pdf-fetch.jsonl`. Successful supplemental PDFs are hash-named under `publications/`. The original `pdf-extraction-drafts.jsonl` was left untouched.
