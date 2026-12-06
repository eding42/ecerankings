<div align="center">

# ECERankings.org

*Metrics-based rankings of academic research output modeled on [CSRankings](https://csrankings.org), built on [OpenAlex](https://openalex.org), [Crossref](https://www.crossref.org), and publisher proceedings.*

![License](https://img.shields.io/badge/license-MIT-lightgrey?style=flat-square)
![Views](https://komarev.com/ghpvc/?username=eding42-ecerankings&label=Views&color=1f6feb&style=flat-square)

</div>

---

Ranking math runs in the browser over precomputed static JSON:

<!-- BEGIN DATASET STATS -->

| Site | Scope | Venues | Papers | Entries | Institutions |
|---|---|---:|---:|---:|---:|
| [ECERankings](https://ecerankings.eding.dev/) | ECE journals & conferences | 20 areas · 71 venues | 818,314 | 215,506 | 9,348 |
| [BiologyRankings](https://ecerankings.eding.dev/biology/) | Biosciences & biomedical journals | 12 areas · 36 venues | 267,604 | 133,196 | 5,784 |
| [EarthSpaceRankings](https://ecerankings.eding.dev/earth-space/) | Astronomy, planetary, geo & climate | 4 areas · 27 venues | 300,550 | 132,065 | 10,509 |

<!-- END DATASET STATS -->

Explore presets: [World rankings](https://ecerankings.eding.dev/#region=world) · [Circuits & Devices](https://ecerankings.eding.dev/#areas=circuits,devices) · [Compare Georgia Tech vs. MIT](https://ecerankings.eding.dev/#compare=I130701444,I63966007&view=compare)

## Methodology

- **Adjusted count ($c_i$):** Each paper contributes 1.0, split evenly among its authors and the institutions listed on that paper.
- **Overall score:** Geometric mean across $n$ selected areas, including areas that score zero:

$$\text{score} = \left(\prod_{i=1}^{n} (1 + c_i)\right)^{1/n} - 1$$

- **Venues & fields:** Curated journals and conferences in [data/areas.json](data/areas.json); per-discipline configs in [data/fields.json](data/fields.json); full methodology in [docs/methodology.md](docs/methodology.md).

## Running locally & testing

Serve `site/` with any static web server:

```sh
python3 -m http.server --directory site 8000
```

Pipeline scripts and Python tests use Python 3.11+ stdlib only; frontend tests use Node.js:

```sh
python3.12 -m unittest discover -s tests -p 'test_*.py'
node --test tests/frontend/*.test.mjs tests/test_rank_history.mjs
```

Browser layout tests use optional Playwright; see [tests/frontend/README.md](tests/frontend/README.md).

## Data pipeline

```mermaid
flowchart LR
    OA["OpenAlex (Journals & Native Works)"] --> CACHE["cache/ works.jsonl"]
    CR["Crossref (IEEE/ACM Conferences)"] --> BF["DOI Backfill (OpenAlex Affiliations)"] --> CACHE
    PUB["ML Proceedings & Publisher PDFs"] --> PDF["600 DPI PDF Extraction & Verification"] --> CACHE
    CACHE --> ADJ["Affiliation Map & Adjudication"]
    CACHE --> AGG["aggregate.py & split.py"]
    ADJ --> AGG
    AGG --> SITE["Static JSON + Browser Ranking Engine"]
```

1. **Prerequisites:** Pull `cache/` via `git lfs pull` and set `OPENALEX_API_KEY` in `.env` when harvesting.
2. **Build & verify:** Candidate builds, verification, and Cloudflare Pages packaging follow [docs/refresh-runbook.md](docs/refresh-runbook.md) and [docs/ml-pipeline.md](docs/ml-pipeline.md).

## Contributing & license

Changes to venue lists, methodology, or institution mappings need primary-source evidence and must pass the test suite. Licensed under the [MIT License](LICENSE).
