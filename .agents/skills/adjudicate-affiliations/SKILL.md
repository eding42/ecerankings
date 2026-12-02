---
name: adjudicate-affiliations
description: Resolve unmatched or ambiguous affiliation strings (Crossref free text, publisher-PDF author blocks, normalizer review rows) to OpenAlex institutions, using pipeline/adjudication.py so every decision is validated, evidenced, replayable, and regression-checked. Use after normalization or after any harvest that adds raw affiliation strings.
---

# Adjudicate affiliations

`aggregate.py` consults `data/affiliation-map.csv` **only when an authorship has no `institutions`** (Crossref works, publisher-PDF extractions from `harvest_ml.py`, unresolved backfills). One row moves credit for every paper carrying that string.

Use `pipeline/adjudication.py` (`queue`, `search`, `apply`, `replay`, `check`) so metadata comes from `data/institutions.json`, decisions append to `data/affiliation-decisions.jsonl`, and changes survive normalizer reruns. **Never hand-edit adjudicated CSV rows.**

## Preconditions

1. **`data/institutions.json` exists** (tracked local index of ~54k institutions; do not stage local edits to it).
2. **No other map writer is running:** `pgrep -af "normalize_|fix_|adjudication"`. (`apply` exits `3` if the map changed mid-run.)
3. **Scope cache:** pass `--cache-dir <staged>` for staged harvests (e.g., `.tmp/ml-harvest/cache`).
4. **Optional semantic pre-pass:** `.venv/bin/python pipeline/normalize_semantic.py --all-cached` creates `auto`/`review` rows; without `.venv`, `queue --only-unmapped` queues new strings directly.

## Workflow

### 1. Baseline
```bash
python3.12 pipeline/adjudication.py check > .tmp/adjudication/check-before.txt
```

### 2. Queue
```bash
python3.12 pipeline/adjudication.py queue --out .tmp/adjudication/run-<date> --batch 20
# Or only unseen strings in a staged cache:
python3.12 pipeline/adjudication.py queue --cache-dir <staged> --only-unmapped \
    --out .tmp/adjudication/ml-<date> --batch 20
```
Work top-down (batches are sorted by credited share). Use `--limit` for bounded runs.

### 3. Decide
Fan out batches to subagents (return JSON only; never edit files directly). Valid `decision` values:
- `supported` — current `education` mapping is right (`institution_id` required).
- `corrected` — different `education` institution is right (`institution_id` required).
- `noneducation` — company, lab, government body, or independent hospital naming no university (`institution_id` only if the index record matches that exact org's name & country; otherwise `null`, never a university's).
- `joint` — string names 2+ universities, including a degree-granting constituent school beside its parent (Télécom Paris + IP Paris). Credit splits evenly (`institution_ids`: every named education institution). A company, investor, hospital, or internal department/institute beside one university is not `joint`.
- `unresolved` — unknowable or garbage (`institution_id` none).
- `needs-policy` — requires a methodology decision not covered by the [credit policy](../../../docs/refresh-runbook.md) (`institution_id` none; stays in review).

Return one object per queued row:
```json
{"key": "...", "raw_affiliation": "...", "decision": "corrected",
 "institution_id": "I219193219",
 "evidence": "Case variant of 'Purdue University'; no campus named -> flagship West Lafayette",
 "decided_by": "<model>"}
```

**Search locally first:** `python3.12 pipeline/adjudication.py search "<name>"` (hit OpenAlex `/institutions?search=` only if missing locally).

**Decision rules:**
- **Identify by name, never by city/country alone:** e.g. "Qualcomm, San Diego" ≠ UCSD; "MERL, Cambridge, MA" ≠ Cambridge; "AMD, Austin" ≠ UT Austin.
- **Multi-campus systems require a named campus or identifying city:** bare "University of California" is `unresolved` (never default to UCSF). Check San Francisco before San Diego.
- **Case/spacing variants must agree** with already-adjudicated `variants` unless the string states otherwise.
- **Acronyms** are accepted only when official for that institution; otherwise `unresolved`.
- **Same-name cross-country homonyms** (Northeastern US vs. CN, Southeast CN vs. BD, Northwestern US vs. PH, Soochow CN vs. TW) require location evidence in the string; otherwise `unresolved`.
- **Evidence quotes the string itself**, never external knowledge of an author's career.

### 4. Apply, QA, Replay
```bash
python3.12 pipeline/adjudication.py apply .tmp/adjudication/run-<date>/decisions-*.json --dry-run
python3.12 pipeline/adjudication.py apply .tmp/adjudication/run-<date>/decisions-*.json
python3.12 pipeline/adjudication.py check
```
Fix or drop rejected decisions (use `--override` only with per-row evidence correcting an earlier `manual` row). After any normalizer rerun, restore ledger decisions with `replay --dry-run` then `replay`.

For `fix_*` repair workflows and adding traps to `data/adjudication-traps.csv`, see [QA and bulk repairs](references/qa-and-repairs.md).

### 5. Report & Verify
Write `data/reports/adjudication-<date>.md` (outcomes, credited share, rejections, before/after trap & `check` counts, new traps, `needs-policy` items), then run the `verify-data` skill (phases 2 and 4).

## PDF vs. OpenAlex conflicts
Per-paper conflicts (`evidence.pdf_openalex_conflicts` from `harvest_ml.py`) are resolved against 600 DPI page renders via the `verify-pdf-affiliations` skill, not as map rows.
