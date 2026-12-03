# Continuation report — completed 2026-11-12 (America/Los_Angeles)

Follow-up to the staged paper-specific affiliation search across eight English journals (2016–2025). All changes and outputs remain inside this dated task directory. The original extraction draft, staged venue cache, live cache, affiliation map, registry, and site data were not modified.

## Crossref retry queue

The initial Crossref index contained 1,931 HTTP 429 DOI outcomes; 16 had already been retried successfully at the prior checkpoint. This continuation retried all remaining 1,915 DOI records sequentially, with a two-second minimum interval and `Retry-After` handling plus adaptive backoff on any 429.

- All 1,915 new requests returned HTTP 200. There were no new 429s or request errors.
- Across all 1,931 prior 429 records, 1,931 now have a successful HTTP 200 retry. **Remaining without a successful retry: 0. Unattempted: 0.**
- The 1,915 newly retried records had 1,638 exact ordered byline matches and 277 byline mismatches. The earlier 16 had 15 matches and 1 mismatch. Total: 1,653 aligned, 278 misaligned.
- No retry returned any exactly byline-aligned Crossref author affiliation strings: 0 affiliation slots added.
- Each retry result is recorded per DOI in `continuation-crossref-retries.jsonl`. The original 429 outcomes remain intact in `crossref-index.jsonl`.

## Additional OA landing-page and PDF discovery

Checked four previously unvisited OpenAlex-listed OA landing-page locations. Two returned HTTP 403 and two loaded without exposing a PDF link. The results were appended to `oa-landing-pages.jsonl`.

Across the full ledger there are 119 location rows / unique landing pages covering 96 DOI records. HTTP outcomes: 66×200, 21×202, 14×302, 13×403, 1×404, 1×400, 1×308, 1 request error, and 1×429. Twenty-seven page rows exposed links, totaling 30 link targets; several were duplicates or unrelated repository license/takedown documents. PDF fetch outcomes remain recorded in `continuation-pdf-fetch.jsonl`: 26 attempt rows, 15 HTTP/access errors, 5 non-PDF or oversized responses, and 6 successful responses. Those successes represent 5 distinct SHA-256 files across 3 DOI records. One record yielded an article copy plus two repository policy/license placeholders. The total publication directory now contains 82 files; 81 distinct PDF contents were screened.

## PDF title, byline, and version screening

`pdf-content-audit.jsonl` records each distinct downloaded PDF’s DOI, staged title/byline, source URL, SHA-256, page count, PDF metadata, extracted title-token overlap, first-pages byline name checks, and version label when available from Unpaywall.

- 46 files are article-PDF candidates: title and at least one staged author name matched in the first three pages.
- 31 match the staged title, but no staged author name was automatically confirmed in the first three pages. They remain unresolved for byline validation.
- 4 are placeholders or wrong documents: one unrelated/one-page file, two one-page corrigenda, and one repository license template. They are not usable as the target article’s author-affiliation evidence.
- Source labels: 37 submitted versions, 8 accepted versions, 31 published versions, and 5 with no explicit Unpaywall version label. The title/byline checks screen paper identity; the 37 submitted manuscripts are not represented as versions of record.
- No PDF affiliation was applied. No new PDF was image-verified. The existing `pdf-extraction-drafts.jsonl` remains untouched.

## Remaining affiliation evidence gaps

- Crossref retry queue: **0 of 1,931 prior 429s remain without a successful retry; 0 unattempted.**
- Crossref affiliation evidence from the retries: **0 author slots added**.
- Existing staged discovery still has 3,004 author slots without a paper-specific institution, including 49 with only unresolved OpenAlex raw affiliation strings (per the original discovery checkpoint).
- The acquired PDFs are evidence candidates only. Thirty-one need byline confirmation; the 46 automatic title/byline candidates and all version labels still require rendered-page review before any affiliation can be accepted.
- Most remaining works have no accessible OA PDF candidate in the discovered OpenAlex/Unpaywall locations. 403/429, 202, redirects without a PDF, and other access outcomes remain explicit in the landing-page and fetch ledgers.

## Boundaries

No author profiles, current biographies, or non-paper-specific sources were used. No affiliation evidence was applied or adjudicated. No live cache, map, registry, site data, or shared PDF draft file was changed.
