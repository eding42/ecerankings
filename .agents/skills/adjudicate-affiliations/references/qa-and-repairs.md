# QA, bulk repairs, and trap maintenance

## QA & repair proposals

```bash
python3.12 pipeline/adjudication.py check          # traps must not regress (exit 0 when all pass)
python3.12 pipeline/verify.py --field ece --phase 4
python3.12 pipeline/fix_country_mismatches.py      # writes proposals under .tmp/adjudication/evidence-fixes/
python3.12 pipeline/fix_acronym_collisions.py --report
python3.12 pipeline/fix_name_mismatches.py --report
python3.12 pipeline/fix_campus_clusters.py
```

Review `fix_*` output before passing `--apply` or converting proposals into ledger decisions so they replay.

`fix_country_mismatches.py` never edits the map directly; it writes decision files under `.tmp/adjudication/evidence-fixes/`:
- `country-corrections.json`: string names country X and exactly one same-named education institution is in X (skim, dry-run, apply).
- `company-noneducation.json`: company string credited to a university (review the pattern before applying).
- `needs-adjudication.csv`: country contradictions needing human/subagent judgment plus already-`manual` contradicted rows.

Queue non-mechanical suspect rows directly:

```bash
python3.12 pipeline/adjudication.py queue --suspect --out .tmp/adjudication/suspect-<date> --batch 20
```

`apply` refuses rows that are already `manual` unless `--override` is passed; use `--override` only for files re-deciding those rows one by one with evidence.

Both normalizers invoke `pipeline/affiliation_evidence.py` on new strings, but existing map rows are repaired only via the workflow above.

## Regression traps

Add a trap row to `data/adjudication-traps.csv` whenever you find a new error class.
Format: `raw_affiliation, expect, why, absent_ok`, where `expect` uses `id:I…`, `not:I…`, or `noneducation` (semicolon-separated clauses allowed).
