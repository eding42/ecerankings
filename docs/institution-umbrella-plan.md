# Institution umbrellas: plan

Status: Biology v7b is ready for release review. The “Includes” display and
rollups for ECE and Earth & Space are pending. The exploratory measurements
below are from 2026-12-08.

The December 2026 Biology release reuses the published source cache and applies
the dated decisions in `data/institution-umbrellas-biology.json`. The lineage
inventory in `data/institution-units.csv` is for discovery. Its suggested
actions do not drive aggregation.

The blind audit of Biology v7 found 4 confirmed errors in 200 credit-weighted
draws, at seed 91253. Counting both disputed draws raises the result to 6 of
200, the audit limit. v7b corrects the confirmed errors and related findings
from source review. It was rebuilt and verified, and did not receive a second
independent sample.

## Goal

One ranked row per university, with the units OpenAlex files as its children
(medical schools, labs, institutes, hospitals) counted in it and shown in a
breakdown. This replaces the hand-written `MEDICAL_SCHOOLS` list and the
Biology rule that a hospital is never rolled up, so `docs/methodology.md` must
change with it.

## What the data says

Units with a university parent that appear in 2016–2025 papers:

| Field | Units | Of which universities themselves | Institutions missing from the local index |
|---|---|---|---|
| ECE | 2,689 | 468 | 4,686 |
| Biology | 2,715 | 407 | 2,815 |
| Earth & Space | 1,428 | 317 | 1,326 |

Copying every child link is unsafe:

- Federations are parents of real universities (University of London over
  University College London and King's; Université de Lyon).
- Some units have several parents (Ragon Institute, Chan Zuckerberg Biohub).
- Duke's medical center sits under "Duke University Health System", which
  OpenAlex types as a university, so Duke falls from 629 to 496 in Biology.
- École Normale Supérieure - PSL is typed `other`, so an automatic rule would
  remove it from the ranking.
- `related` links are looser still (Houston Methodist is related to Cornell).
  They are never used.

## Credit rules

1. A unit with its own legal status that awards its own degrees stays separate.
2. A unit that at least one university owns or runs counts for those
   universities, even when it shares the unit with an agency or hospital such as
   CNRS or NOAA. The non-university partner gets nothing.
3. A listed parent that does not own the unit (a network or federation) is
   ignored. The university that does own it gets the credit.
4. A unit no university owns or runs stays separate.
5. If the author also lists one of the owning universities, that listing takes
   the credit and the unit adds no other.
6. Otherwise a unit with several owning universities is split evenly.
7. Credit follows publication time. A unit that was independent for most of the
   ranked years stays separate.
8. Aliases apply first. Native OpenAlex institutions and affiliation-map results
   then go through the same rules.

An earlier Biology trial rolled up every non-university child, let a listed
parent take precedence, and merged only the already reviewed university
children. Adjusted counts, 2016–2025:

| School | Now | Trial | US rank |
|---|---|---|---|
| MIT | 1,237 | 1,330 | 6 → 4 |
| Harvard | 3,897 | 3,933 | 1 → 1 |
| Berkeley | 914 | 922 | 14 → 14 |
| Cornell | 940 | 940 | 9 → 8 |
| Duke (needs review) | 629 | 496 | 15 → 19 |

Total credit rises 1.3%. Letting a listed parent take precedence cuts the number of schools losing more than 5
credit and 2% from 15 to 8.

## Decisions needed

| Question | Recommendation |
|---|---|
| Which fields? | Biology first, then ECE. |
| Earth & Space ranks labs, observatories and government centers on their own. Absorb the university-owned ones? | Not in the first pass. Measure, then decide. |
| Large separate labs such as Johns Hopkins APL in ECE | Roll up, as a child, and show it in the breakdown. |
| Predecessors of merged universities (Paris Descartes, Paris Diderot, Pierre-et-Marie-Curie) | Treat as its own review, not part of this change. |

## Work

### 1. Unit table

- Fetch a dated OpenAlex snapshot for every institution in the three caches.
  Do not edit `data/institutions.json`.
- Commit `data/institution-units.csv`: unit ID and name, type, country, parent
  IDs, action (`rollup` or `separate`), basis (`rule` or `reviewed`), evidence
  URL and date.
- `lineage` is not consistently ordered. Find the nearest parent by comparing
  ancestor sets, never by position.
- Aggregation reads only this table, so an OpenAlex change cannot move rankings
  without a diff.

Done when: every unit seen in any field has a row, and a test pins IDs to names
and countries.

### 2. Review

Check every unit: 4,225 in the table built on 2026-12-09 (a fresh snapshot
finds more than the local index did).

- First pass: batches of about 40, up to six subagents at a time. For each unit,
  answer whether it belongs to the listed parent, was part of it for the ranked
  years, and is a university in its own right, with a link to the unit's or
  university's own site. "Unsure" is a valid answer.
- Second pass, by a stronger reviewer: every answer that departs from the
  credit rules or is unsure, every university child, unit with several parents,
  federation or health system parent, cross-country link, and any unit that
  moves a top-200 school by 5 credit or 1%.
- Audit: judge 200 first-pass rows blind, weighted by credit. Limit: 3% wrong,
  the same as the affiliation map audit.
- Run two batches first and check them by hand before starting the rest.

Done when: every unit has a decision with evidence, nothing is left unsure
without a stated default, and the audit passes.

### 3. Pipeline

- One shared resolver used by `aggregate.py` and `aggregate_biosciences.py`.
- Add the unit table to the aggregation cache fingerprint. Without this, cached
  venues keep the old credit.
- Write a per-unit breakdown beside the ranking data, for units above a size
  threshold.
- Add traps for the cases above (Duke, ENS-PSL, University of London) to the
  verification suite.
- Gate: list every school losing more than 5 credit and 2%; each needs a stated
  cause before release.

### 4. Display

- The expanded row and the institution page show "Includes" with each major unit
  and its count.
- An author can list a university and its unit on one paper, so the breakdown is
  "of which", and lines need not add to the total.
- A paper tagged only with the parent cannot be assigned to a unit.
- Faculty headcounts do not change.

### 5. Release

Per field: staged build, `verify.py`, seeded audits, rank comparison against the
live data, then promotion and a PR. Biology and ECE ship separately. Update
`docs/methodology.md` and the public methodology page in the same PR.

## Not solved by this

Hospitals that OpenAlex only marks `related` (Mass General, Brigham and Women's)
still give Harvard nothing when listed alone. Counting them needs its own
source-checked decision for each hospital.
