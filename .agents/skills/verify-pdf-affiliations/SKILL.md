---
name: verify-pdf-affiliations
description: Check PDF-extracted author affiliations against rendered page images using the user's chosen subagent model, with one draft checkpoint per paper and validation before applying results. Use after harvest_ml.py's pdf stage, or whenever PDF affiliations need checking.
---

# Verify PDF affiliations against the page image

- **You** orchestrate in the active session and write accepted `pdf-verify/results/` files after checking drafts.
- **Worker subagents** read images one paper at a time following [the verifier contract](references/verifier-contract.md) (mirrored in `.claude/agents/pdf-affiliation-verifier.md`) and write draft `paper-NNNN.json` checkpoints only inside their assigned `ai_temp/` directory.
- **`harvest_ml.py`** prepares batches and applies validated results; it never calls a model.

The final PDF is the version of record, resolving layout failures in `pipeline/pdf_affiliations.py` (pre-name marks shifting authors, merged affiliation strings) and PDF-vs-OpenAlex conflicts.

## 1. Prepare (skip if batches exist)

```bash
python3.12 pipeline/harvest_ml.py --venue <v> --year <y> --stage verify-prep [--verify-sample 200] [--verify-limit N]
python3.12 pipeline/harvest_ml.py --venue <v> --year <y> --stage verify-status
```

`verify-prep` renders 600 DPI crops (`RENDER_DPI` in `pipeline/pdf_verify.py`) into `pdf-verify/batches/batch-NNNN-<hash>.json` (~15 papers each) across `review`, `conflict`, and `sample` queues. Never enlarge a low-res PNG; re-crop from the source PDF at 600 DPI when glyphs are ambiguous.

## 2. Confirm missing model and scope choices

Show the `verify-status` totals, then ask only for choices not already set in the session:
1. **Verifier model** (user chooses from available vision-capable models; state which provider supplies usage).
2. **Scope:** Pilot (2 batches, recommended for a new venue/year), Review queue only, or Everything pending.
3. **Concurrency** (optional; default ~6 per wave, respecting provider slot limits).

## 3. Fan out

Before scaling a new venue layout, model, execution mechanism, or render setting, read [run qualification](references/run-qualification.md) and run a bounded pilot including dense author blocks.

For each batch:
1. Create a unique run directory under gitignored `ai_temp/pdf-affiliation-verification/` (never overwrite prior attempts).
2. Copy the batch JSON into that directory and save `run.json` (`batch`, `batch_sha256`, `model`, `mechanism`).
3. Give each worker its immutable saved batch path, `model`, `output_dir`, exact paper/author counts, and instruction to follow `references/verifier-contract.md`. Ensure the worker has image-read and directory-write tools (and check progress with `python3.12 .agents/skills/verify-pdf-affiliations/scripts/check_checkpoints.py <output_dir>`).

If a mechanism drops mid-batch, preserve partial checkpoints and reduce batch size rather than endlessly retrying identical large assignments.

## 4. Validate, spot-check, and accept

Read back saved `paper-NNNN.json` files (do not rely on a worker's completion claim). Verify every task appears once with matching `batch`/`model`/`task` and complete author names/indexes/order. Leave incomplete or invalid runs in `ai_temp/`.

Spot-check ~5 disagreement images yourself (especially dense or symbol-keyed layouts), inspecting `raw_marks`, `affiliation_legend`, and verdicts separately. For pilots, compute denominators per [run qualification](references/run-qualification.md) and ask before scaling.

Once checks pass, write `pdf-verify/results/<batch filename>`:
```json
{"batch": "<batch filename>", "model": "<model used>", "via": "subagent:pdf-affiliation-verifier",
 "results": [ ...unchanged draft result objects in batch order... ]}
```

## 5. Apply, rebuild, report

```bash
python3.12 pipeline/harvest_ml.py --venue <v> --year <y> --stage verify-apply
python3.12 pipeline/harvest_ml.py --venue <v> --year <y> --stage build
python3.12 pipeline/harvest_ml.py --venue <v> --year <y> --stage gates
```

Check `pdf-verify/apply-problems.json` if written. Report batches/images by kind, model + mechanism used, verdict counts, spot-check findings, `pdf_verification` gate vs. 98%, coverage before/after, and new parser failure patterns.
