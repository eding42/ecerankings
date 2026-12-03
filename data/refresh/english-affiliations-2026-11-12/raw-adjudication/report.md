# Raw affiliation adjudication proposal — 2026-11-12

- Source slots reviewed: 51
- Distinct raw strings: 39
- Proposed outcomes by distinct string: {'unresolved': 35, 'corrected': 2, 'needs-policy': 2}
- Proposed outcomes by slot: {'unresolved': 43, 'corrected': 6, 'needs-policy': 2}

## Verified candidates

- **University of Southern Denmark — I177969490 (DK, education):** two raw variants, 7 author slots. Both strings explicitly contain “SDU” and “DK”; the ID metadata and country were checked in the local institution index.

## Needs policy / unresolved

The specific strings and paper-level context are retained in `staged-queue.json` and `source-slots.jsonl`. `needs-policy` is reserved for plausible but non-unique/local-index-mismatched entities. Other non-identifying strings remain `unresolved`.

## Replay and validation

`decisions.json` is formatted for `pipeline/adjudication.py apply`. Dry-run result is recorded in `dry-run.txt`. The dry run reads the current map and makes no edits. No live map, ledger, cache, or other project file was changed.

Baseline and post-proposal `check` output are preserved as `check-before.txt` and `check-after.txt`. Both report 0 traps (0 pass, 0 fail); this proposal did not alter the map or ledger.

## Staged application

Two corrected strings were applied to an isolated copy of the map with `pipeline/adjudication.py`; the accepted decisions and ledger are `staged-accepted-decisions.json` and `staged-affiliation-decisions.jsonl`. These cover six author slots, not seven as incorrectly stated under Verified candidates above. The department identity is supported by the university's [policy document](https://www.sdu.dk/-/media/files/om_sdu/institutter/ikv/forsiden%2Bog%2Bkommende%2Barrangementer/open%2Bscience%2Bpolicy%2Bih%2Bisk%2Bog%2Bikv%2B29%2Bapril%2B2021.pdf) and [department research page](https://www.sdu.dk/en/om-sdu/institutter-centre/iks/forskning). The staged map check is in `staged-check.txt`; zero traps exist in the configured trap file, so zero failures is not an exercised trap suite. Existing map warnings persist. Neither the staged cache nor live map was modified; a future candidate aggregation must be configured to consume the staged evidence and map.
