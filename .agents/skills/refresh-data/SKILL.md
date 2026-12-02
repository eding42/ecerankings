---
name: refresh-data
description: Use when asked to refresh, rebuild, validate, promote, or publish the ECERankings data end-to-end, including "push the new data", monthly/quarterly refreshes, and release packaging.
---

# Refresh and publish rankings data

Read `docs/refresh-runbook.md` in full before running anything. It is the
authoritative procedure: preflight, the validated release path, stop
conditions, commit paths, and the Cloudflare deploy step.

Do not reconstruct the steps from `README.md` or memory. The runbook exists
because direct writes into `site/data` bypass the hash gates and regression
baseline.

## Non-negotiables

- Follow `AGENTS.md` for approval boundaries, `origin/main` checks, and excluded git paths ("Refresh" = build + verify + report; "Push the refresh" = branch + PR; "Merge/deploy" = separate approval).
- `main` is the live site: merge the PR into `main` first (which deploys via GitHub Actions), and use Wrangler fallback only from an up-to-date, clean `main` checkout.
- Stop on any critical `verify.py` finding, an unexplained high finding that
  unchanged `main` does not have, a coverage drop over 5 percentage points, or
  an artifact hash mismatch. Report; do not promote.
- Do not run `normalize_semantic.py` in an automated refresh; it is
  non-deterministic and needs `.venv`.

## Handback & phase handoffs

Report the scope, cache/works counts, coverage before and after, regressions,
top movers, the manifest path and hash, and any skipped steps. State clearly
whether the candidate was promoted and whether anything was pushed.

When handing off between phases (collection → adjudication → build/verify →
promote/deploy), write `.tmp/refresh-handoff.md` with the active `--field`,
authorization level, verified decisions, exact staged paths/hashes, audit seeds,
and next command.
