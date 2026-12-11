# Refresh and publish

Use Python 3.11+, Git LFS, a materialized source cache, and the OpenAlex key in
the ignored root `.env`. Methodology and venue decisions belong in `docs/methodology.md`
and the venue registries; a refresh does not change them.

All three fields release the same way. Every release command takes
`--field ece|biology|earth-space` (default `ece`) and reads the field's
registry, cache, credited institution types and site data directory from
`data/fields.json`:

| Field | Registry | Cache | Site data |
|---|---|---|---|
| `ece` | `data/areas.json` | `cache/` | `site/data/` |
| `earth-space` | `data/areas_earth_space.json` | `cache/` (shared with ECE) | `site/earth-space/data/` |
| `biology` | `data/areas_biosciences.json` | `cache_biosciences/` | `site/biology/data/` |

Below, `<field>`, `<cache>` and `<site-data>` stand for one row of this table.

## Authorization

| Request | Authorized work |
|---|---|
| Refresh data / prepare a release | Collect, build, verify, report |
| Push the refresh | Commit to a review branch, push, open a PR |
| Merge / deploy | Merge the approved change or publish the accepted release |

Stage explicit paths and present the change before committing. Push requires
its own confirmation. Never infer production publication from a review-branch push.

`main` is the main site: `origin/main` must always reflect the published public
copy. Before starting or pushing a new copy, fetch and reconcile the working
branch with `origin/main` (the local `main` checkout may be stale; check
`git rev-list --left-right --count origin/main...HEAD`). Merge the accepted
release into `main` through its approved PR before packaging or deploying; never
deploy from a feature branch or worktree.

## 1. Prepare and collect

```sh
git lfs install
git lfs pull --include='cache/**,site/data/author-info.csv'
python3 pipeline/verify.py --all
```

Save the verification output as the baseline. Do not harvest over LFS pointers.
Use staged collectors with explicit scope and request limits:

```sh
python3 pipeline/refresh_openalex.py --venue jssc --year-range 2025 2025 --dry-run
python3 pipeline/refresh_openalex.py --venue jssc --year-range 2025 2025 \
  --out-cache .tmp/refresh/journals/cache --manifest .tmp/refresh/journals.json \
  --max-list-requests 100 --refresh
python3 pipeline/refresh_conferences.py --venue iedm --years 2024 2025 \
  --output .tmp/refresh/conferences/cache --report .tmp/refresh/conferences.json
```

The journal tool clips years to `data/source-first-years.json`. Conference
membership must match the registered edition source and DOI scope. Reuse
completed outputs only when their recorded hashes match. Failed requests stay
unresolved, not empty observations. For ML, follow [ml-pipeline.md](ml-pipeline.md).

Backfill or normalize only the intended cache tree. Use the stdlib normalizer
by default; the semantic normalizer is optional and should run separately.
Adjudicate new raw strings, replay prior decisions after normalization, and run
`pipeline/adjudication.py check`. Do not accept author-profile affiliations.

Publication-specific affiliation corrections are recorded in
`data/refresh/authorship-corrections-*.jsonl`. Replay each file into the ECE
candidate before generating its refresh manifest (the commands show one file):

```sh
python3 pipeline/apply_authorship_corrections.py --cache-dir <candidate-cache> \
  --decisions data/refresh/authorship-corrections-2026-11-25.jsonl
python3 pipeline/apply_authorship_corrections.py --cache-dir <candidate-cache> \
  --decisions data/refresh/authorship-corrections-2026-11-25.jsonl --apply
```

`authorship-corrections-northwestern-2026-11-26.jsonl` credits authors whose
affiliation is a bare "Northwestern University" where page 1 of that paper also
prints a northwestern.edu address. The bare name itself stays unmapped, because
other universities share it. A paper without a DOI is matched by its exact
cached record id.

The first command validates without writing. Each correction requires publisher
evidence, an exact complete byline and author position, and the expected prior
institution set. A mismatch requires renewed review; never relax those guards.
The original affiliations remain in the corrected authorship. The tool refuses
to apply directly to the published ECE cache. This path does not change the
normal precedence of native institutions and the raw-affiliation map.

`audit_credit_paths.py --cache-dir <candidate-cache> --seed <seed> --out <new-dir>`
samples the production resolver's credited authorships. Its blind file contains
publisher-deposited affiliations only when the full name uniquely matches at
the same position in a complete byline. The sealed file records the credited
targets. Judge the blind file first, then compare; report missing source
evidence separately. Curated, evidenced records for institutions missing from
the local index can be added to `institution-metadata-overrides.json`, which is
hashed by the release builder and also supplements adjudication's local index.

Affiliation credit policy (user rulings, 2026-11-23):
- A university's own hospital or medical centre credits the university; an
  independent medical centre with no university named credits nobody.
- A string naming one university credits that university; companies, hospitals
  and non-university bodies named beside it are ignored.
- A string naming two or more universities (a joint institute) is a `joint`
  decision with `institution_ids`. The map row gets status `joint`, with the
  members joined by `|` in `institution_id` and ` | ` in `institution_name`.
  `aggregate.py` splits the author's `1/N` share evenly across them. Native
  OpenAlex institutions on an authorship still take precedence over the map.
- A constituent establishment that grants degrees under its own name, named
  beside its parent university or federation (Télécom Paris with Institut
  Polytechnique de Paris, Grenoble INP with Université Grenoble Alpes,
  Instituto Superior Técnico with the University of Lisbon), is `joint` too:
  native OpenAlex lists both on such authorships and `aggregate.py` does not
  roll lineage up, so splitting keeps the map and native paths consistent. A
  string naming only one of them credits only that one. A department, faculty,
  college, lab or research institute inside a university (Courant Institute,
  Gatsby Unit) is not a second institution: credit the university. (Agent
  default, 2026-11-24; veto by asking for parent-only or school-only credit.)
- A company, investor or lab named beside one university does not make a
  joint row: "MIT & Sequoia Capital" credits MIT, and "MIT-IBM Watson AI Lab"
  credits MIT (this supersedes the 2026-11-19 trap that kept it uncredited).
- A university system or federation named beside a member (CUNY, University of
  California, Université de Lyon, Université de Toulouse, HESAM, Paris-Est Sup)
  credits the member only; named alone, it credits the system's own record.
- A CUHK unit placed in Shenzhen (School of Data Science, School of Science and
  Engineering, SRIBD, AIRS, FNii, "(Shenzhen)") credits CUHK-Shenzhen; CUHK's
  own Shenzhen Research Institute credits CUHK. (Agent defaults, 2026-11-24.)

Preserve explicit prior adjudication rulings when auditing: the user rule dated
2026-11-20 in `data/adjudication-traps.csv` assigns the full bare name
"Northeastern University" to the US institution. This is an exception to the
general homonym rule, not country evidence. Report it as a policy-based
resolution. A missing country is otherwise unresolved when the same full name
identifies distinct institutions in different countries. The existing Purdue
University trap retains its flagship resolution, also used in the adjudication
skill's example; distinguish that full name from the bare fragment "Purdue".
An unqualified University of Maryland string needs campus evidence.

## 2. Build an isolated candidate

`prepare_refresh.py` can combine complete collector outputs with an immutable
baseline. Supply `--baseline`, `--out`, `--report`, and the matching
`--journal-cache`/`--journal-manifest`, `--conference-cache`/`--conference-manifest`,
and optional `--ml-cache`/`--ml-manifest` paths. It retains unresolved scope and
quarantine evidence. Its output becomes the candidate cache below.

```sh
python3 pipeline/refresh_manifest.py --cache-dir <candidate-cache> --out .tmp/refresh.json
python3 pipeline/build_release.py --field <field> --cache-dir <candidate-cache> \
  --refresh-manifest .tmp/refresh.json --out .tmp/release-<field>
```

The builder checks source hashes, rejects writes into the field's site data,
aggregates, splits, writes `institutions.json` (name, country, and the type each
institution was credited under), reconciles credit across the CSV and JSON
artifacts, and records code, input and artifact hashes in `manifest.json`.
Biology's aggregator also produces all-institution tables; the release keeps the
education-only tables the site ranks. Direct aggregation must always be
followed by splitting.

When present, `data/institution-umbrellas-biology.json` supplies the reviewed
Biology rules. The builder copies the rules into the candidate and records their
hash. Promotion checks that copy against the rules in the checkout.
Passing `--institution-umbrellas` to the builder creates a comparison preview
that cannot be promoted.

## 3. Verify before promotion

```sh
cp <site-data>/.coverage-snapshot.json <site-data>/.ranking-snapshot.json .tmp/release-<field>/
python3 pipeline/verify.py --field <field> --all --cache-dir <candidate-cache> \
  --data-dir .tmp/release-<field>
python3 pipeline/compare_aggregates.py --reference <site-data> --candidate .tmp/release-<field> \
  --report .tmp/release-diff-<field>.json
```

Copy the snapshots only where the field has them (ECE today).

Review finding changes against the baseline and explain intended credit changes.
Stop for any critical finding, an unexplained high finding that the same checks
do not report on unchanged `main`, regressions, dropped publisher membership,
duplicate keys, inconsistent artifact counts, or hash mismatches.
Also stop when coverage drops more than five points, a known-strong institution
reaches zero, or default-on top-20 membership changes by more than 10% without
a documented cause. Missing source metadata is not evidence of zero papers.

Do not edit `known-strong.json`, methodology, area defaults, or gate thresholds
to clear a failure. Never advance snapshots to hide findings. Accept snapshots
with `--update-snapshots` only after the candidate has been reviewed and the
verifier reports no critical/high findings.

## 4. Promote, commit, and publish

After validation passes:

```sh
python3 pipeline/promote_release.py --field <field> --cache-dir <candidate-cache> \
  --release .tmp/release-<field> --check-only
python3 pipeline/promote_release.py --field <field> --cache-dir <candidate-cache> \
  --release .tmp/release-<field>
```

Promotion refuses a candidate built for another field, checks all source, input
and artifact hashes again, copies the candidate cache into the field's cache
(through Git LFS where it is tracked), removes data JSON for venues or areas the
release no longer has, updates the README dataset table, and writes the release
manifest last. Copy accepted coverage/ranking snapshots from the candidate to
`site/data` separately; they are not promotion artifacts. Keep the previous
release until verification and publication finish.

With commit approval, create a review branch and stage only reviewed paths:

```sh
git switch -c data/refresh-YYYY-MM-DD
git add data/areas.json data/affiliation-map.csv data/excluded-works.csv \
  data/institution-aliases.csv cache site/data site/index.html site/institution \
  site/sitemap.xml README.md
```

For a sister field, stage its registry and `<site-data>` instead of the ECE
paths, plus `README.md`. Rebuilding Biology requires a local copy of
`cache_biosciences/`.

Never use `git add -A`. Exclude `.env`, `.tmp/`, `ai_temp/`, local settings,
`data/institutions.json`, and generated dependency/build directories. State the
scope, unresolved editions, coverage/credit deltas, and validation results in
the PR. Commit, push, and merge only at their authorized levels. Confirm the
accepted release is merged into `main` before packaging a new copy. When splitting
phases across sessions, write `.tmp/refresh-handoff.md` with the active field,
authorization level, verified decisions, staged paths/hashes, audit seeds, and
next command.

**Before opening a PR.** A conflict-free merge only proves the text combined. Rebuild
the branch on current `origin/main` (fetch first; the local `main` may be stale),
resolve overlaps by hand, then run the CI checks from a clean checkout of the
committed files: `python3 -m unittest discover -s tests -p 'test_*.py'`,
`node --test tests/frontend/*.test.mjs`, then `node pipeline/prerender_site.mjs`
(no `git diff` under `site/` afterwards), `python3 pipeline/update_readme_stats.py
--check`, and `python3 pipeline/package_site.py --out <dir>`.
Run `python3 pipeline/update_readme_stats.py` to regenerate the table from the
committed release artifacts without promoting data. A feature that is off unless
configured (such as `facultyDataPath`) keeps rollback to a single `git revert` of
the squash commit.

**Main is the live site.** Merge the PR into `main` before deploying, and deploy
only from an up-to-date `main` checkout with a clean tree (`git switch main &&
git pull`). Never deploy from a feature branch or uncommitted files; the live site
must always match `main`.

**Merging deploys.** GitHub Actions does this automatically:
`.github/workflows/check.yml` runs the tests, checks the prerendered pages and
README stats, and packages the site on every PR.
`.github/workflows/deploy.yml` re-runs those checks on every push
to `main`, deploys with Wrangler, and confirms the live `version.json` names the
commit. Neither downloads Git LFS files. The commands below are the manual
fallback (for example if Actions is down); run them only from a clean `main`.

For an approved Cloudflare publication, package the accepted public files and
deploy with Wrangler. The repo has no Wrangler config file; Wrangler is still
the maintainer's chosen deploy tool, so do not substitute the `cf` CLI.


```sh
git switch main && git pull --ff-only && git status --short   # must be empty
node pipeline/prerender_site.mjs
python3 pipeline/package_site.py --out dist
npx wrangler pages deploy dist --project-name ecerankings --branch main
```

`prerender_site.mjs` writes the default ranking into `site/index.html`, one page per
ranked institution under `site/institution/`, and `site/sitemap.xml`; commit the
result with the data. The packager refuses an `index.html` built from other data.
Only ECE is prerendered. The ECE package includes the `biology/` and
`earth-space/` sites. For every field the packager requires a passing release
manifest whose hashes match each published data file, publishes the same data
layout (registry, institutions, manifest, per-area and per-venue JSON), excludes
CSVs, raw cache data and LFS pointers, and enforces the 25 MiB asset limit.
`package_site.py --field biology|earth-space` packages one sister site alone. Code-only publications still need a valid existing dataset. A Git-connected
Pages project may deploy on a `main` push; confirm that configuration before pushing.
Rollback with the previous Pages deployment or a reviewed Git revert. Do not
publish a partially promoted tree or rewrite provenance hashes to make it pass.
