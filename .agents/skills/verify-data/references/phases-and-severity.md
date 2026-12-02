# Verify data: phases, severity, and blind spots

## What each phase checks

**Phase 1: harvest** (`cache/*/*/works.jsonl`)
- zero-work venues (critical); missing registered years; counts versus `expected_per_year`;
- author completeness; per-venue-year affiliation coverage and regression versus snapshot;
- duplicate IDs and titles; solo-author share; titles that look non-research but are still credited.

**Phase 2: normalization** (`data/affiliation-map.csv`)
- resolution rate and type mix; one institution ID with conflicting countries; geo-heuristic mismatches;
- compound strings; acronym and campus checks; ambiguous lineage; per-area affiliation gap; purity and resolution scorecards.

**Phase 3: aggregate** (`site/data` or candidate `--data-dir`)
- `known-strong` zero audit; venues contributing zero credit; under-collected areas;
- top-50 ranking regression; top-5 per area; authors at several institutions in one area-year; year-over-year outliers; institution cliff drops.

**Phase 4: global audit** (`verify_global.py`). Read this first; critical and high lines print above the others. Each line is one venue or institution, ranked by credit.
- `[map/country]`: a raw string naming one country, mapped to an institution in another (e.g., Southeast University, Nanjing, credited to Southeast University in Bangladesh);
- `[map/company]`: a company string credited to a university through a city name;
- a default-window venue with no papers for a year; a venue-year whose credited share collapses against the venue's own median; a paper count far off its neighbours; single-author items carrying large credit; front matter with authors; years only a few venues cover;
- reference lists that cannot fail (`known-strong` IDs found nowhere, a missing or empty trap file);
- `[drop/retyped]`, `[drop/untyped]`: institutions whose credit is dropped because a map row is typed as a non-credit type, or OpenAlex gave no type, while the index says education;
- `[drop/no-affiliation]`, `[drop/stale]`: venues where most authors carry no affiliation anywhere, and works nothing ever retried.

**Phase 5: author integrity** (`verify_authors.py`).
- `[authors/truncated]`: works with exactly 100 authors against few just below (OpenAlex caps list responses at 100 authorships);
- `[authors/none]`: a venue-year whose author-less share jumps far above the venue's own norm;
- `[authors/duplicate]`: the same author twice in one byline, splitting credit one share too many;
- `[authors/group]`: collaboration or team names filed as authors;
- `[authors/garbled]`: replacement characters, mojibake, HTML entities;
- `[authors/spread]`: authors with five or more institutions on one paper (an affiliation list attached to every author).

## Severity

- **Critical, fix now:** a registered venue or venue-year with no data; a verified venue with zero credit; a `known-strong` institution at zero; a coverage, purity, or resolution regression of 50 points or more; an `adjudication.py check` trap failure or no traps loaded; 25 or more credits mapped across a country or to a company string; a venue-year under 40% of its venue's credited-share median; 50 or more works cut at the author cap; 25 or more credits lost to duplicate or group-name authors; 25 or more credits dropped to a retyped row.
- **High, before the next aggregate:** a venue-year below 70% of its expected floor; coverage under 50%, purity under 30%, or resolution under 50%; a regression of 10-50 points; country conflicts; geo violations; 10 or more works cut at the author cap; an author-less spike; 20 or more garbled names in a venue; a venue with 25% or more of its credit unaffiliated.
- **Medium, investigate:** threshold bands below those; outliers; ranking moves of 10 or more positions; compound strings; stale-works and affiliation-spread lines.
- **Low:** informational and within tolerance, including `[drop/summary]` and `[authors/summary]`.

## Always-flag policy

Coverage, purity, resolution, and lineage findings are never suppressed for "known, unfixable" gaps such as pre-2021 IEEE Crossref metadata. Suppression would let a new regression hide inside accepted red. `verify.py` exits `2` whenever critical or high findings exist; compare the `--report` file against the previous baseline rather than treating a non-zero exit alone as a new regression.

## Known blind spots

- OpenAlex-resolved works keep no raw string in the cache, so `[map/...]` checks cannot see a wrong resolution on that path. Only the random audits and the byline audit reach it indirectly.
- Author-list truncation is detected as a spike at exactly 100. Whether the cache stored `is_authors_truncated` and whether a single-work fetch returns the full list should be checked before building a repair.
- `known-strong.json` and geo-name lists are curated and can be stale. A finding against them is a lead, not proof.
- `harvest_ml.py`'s `audit-sample.jsonl` is for human reading and certifies nothing.
