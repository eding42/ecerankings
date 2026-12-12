#!/usr/bin/env python3
"""Aggregate harvested Biosciences works into institutional adjusted counts.

Supports:
1. Academic-only mode (type == "education", plus accredited degree grantors like UT Southwestern)
2. A university's separately recorded medical school counts toward the university; hospitals are not rolled up
3. Comprehensive mode (all research institutions, crediting HHMI, Broad, NIH, Inserm, CAS)
4. Front-matter / news / preview filtering (Nature d41586, Science news, Cell 1-page intros)
5. Outputs inst-area-year.csv, inst-venue-year.csv, and summary rankings.

Usage:
    python3 pipeline/aggregate_biosciences.py
    python3 pipeline/aggregate_biosciences.py --cache-dir cache_biosciences --out-dir data/biosciences_aggregates
"""

import argparse
import csv
import json
import os
import re
import sys
from collections import defaultdict

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fields import add_field_argument, get_field  # noqa: E402
from aggregate import (  # noqa: E402
    canonical_aliases, institution_id, load_affiliation_map, load_aliases, load_exclusions,
    prepare_affiliation_map, resolve_raw_affiliations, type_corrections,
)
from workkey import work_key  # noqa: E402
CACHE_DIR = os.path.join(REPO_ROOT, "cache_biosciences")
AREAS_JSON = os.path.join(REPO_ROOT, "data", "areas_biosciences.json")
OUT_DIR = os.path.join(REPO_ROOT, "data", "biosciences_aggregates")

# Medical schools that OpenAlex records separately from their one parent
# university. Only schools are merged: a hospital or health system listed
# without the university credits nobody. Also left separate: standalone and
# university-system medical schools, schools run jointly by two universities,
# foreign branch campuses, and schools that were independent institutions for
# most of the ranked years (UT Health San Antonio, until September 2025).
# Every ID is pinned to its OpenAlex name in tests/test_biology_institution_ids.py.
# (university ID, university name, ((school ID, school name), ...))
MEDICAL_SCHOOLS = (
    ('I205783295', 'Cornell University', (('I4387153466', 'Weill Cornell Medicine'),)),
    ('I24943067', 'Fudan University', (('I133868755', 'Shanghai Medical College of Fudan University'),)),
    ('I592451', 'Indiana University', (('I4394709130', 'Indiana University School of Medicine'),)),
    ('I102322142', 'Rutgers, The State University of New Jersey',
     (('I4402554120', 'Rutgers New Jersey Medical School'),)),
    ('I91045830', 'Texas A&M University', (('I125029298', 'Texas A&M Health Science Center'),)),
    ('I139290212', 'Hofstra University',
     (('I4210106353', 'Donald & Barbara Zucker School of Medicine at Hofstra/Northwell'),)),
    ('I44265643', 'Rowan University', (('I4210089330', 'Cooper Medical School of Rowan University'),)),
    ('I164861460', 'Manipal Academy of Higher Education',
     (('I76414455', 'Kasturba Medical College, Manipal'),
      ('I4387153400', 'Kasturba Medical College, Mangalore'))),
    ('I91357014', 'Banaras Hindu University', (('I51317819', 'Institute of Medical Sciences'),)),
    ('I3019271933', 'Nicolaus Copernicus University', (('I4210148386', 'Collegium Medicum in Bydgoszcz'),)),
    ('I63596082', 'Tunis El Manar University', (('I4403386600', 'Faculté de médecine de Tunis'),)),
    ('I169521973', 'University of New Mexico', (('I4405255059', 'University of New Mexico Health Sciences Center'),)),
    ('I180726961', 'Shenzhen University', (('I4210145292', 'Shenzhen University Health Science Center'),)),
    ('I32574673', 'Shantou University', (('I4210120522', 'Shantou University Medical College'),)),
    ('I138006243', 'University of Arizona', (('I4405259572', 'University of Arizona College of Medicine- Phoenix'),)),
    ('I126744593', 'University of Maryland, Baltimore', (('I4405257352', 'University of Maryland School of Medicine'),)),
    ('I33213144', 'University of Florida', (('I61515104', 'University of Florida Health Science Center'),)),
    ('I150149174', 'Mercer University', (('I2801518522', 'Mercer University Health Sciences Center'),)),
)

INSTITUTION_ROLLUP = {
    f'https://openalex.org/{school}': f'https://openalex.org/{university}'
    for university, _, schools in MEDICAL_SCHOOLS for school, _ in schools
}

# Accredited degree-granting medical institutions / graduate schools misclassified by OpenAlex
ACADEMIC_ALLOWLIST = {
    "https://openalex.org/I867280407": "The University of Texas Southwestern Medical Center",
    "https://openalex.org/I1343551460": "The University of Texas MD Anderson Cancer Center",
    "https://openalex.org/I1334819555": "Memorial Sloan Kettering Cancer Center",
    "https://openalex.org/I123431417": "Scripps Research Institute",
}

# A merged school's authorships take the university's name, not the school's.
CANONICAL_NAMES = {
    f'https://openalex.org/{university}': name for university, name, _ in MEDICAL_SCHOOLS
}

def load_registry(path):
    with open(path) as f:
        return json.load(f)

def is_research_article(w, vkey):
    wtype = w.get("type")
    # Disqualify errata, editorials, book reviews, letters
    if wtype in ("editorial", "erratum", "letter", "book-review", "note"):
        return False

    doi = (w.get("doi") or "").lower()

    # Nature portfolio front-matter / magazine items (d41586, d41587, etc.)
    if re.search(r"10\.1038/d\d+", doi):
        return False

    # Science: Exclude news, policy, perspectives without research content
    if vkey == "science" or "10.1126/science" in doi:
        refs = w.get("referenced_works_count")
        if refs is not None and refs == 0:
            return False
        b = w.get("biblio") or {}
        fp = str(b.get("first_page") or "").strip()
        lp = str(b.get("last_page") or "").strip()
        if fp.startswith("e") or lp.startswith("e"):
            return True
        if fp and lp and fp.isdigit() and lp.isdigit():
            if (int(lp) - int(fp) <= 2) and (refs is None or refs < 10):
                return False

    # Cell: Exclude Previews / Voices / Introductions
    if vkey == "cell" or "10.1016/j.cell" in doi:
        refs = w.get("referenced_works_count")
        if refs is not None and refs == 0:
            return False
        b = w.get("biblio") or {}
        fp = str(b.get("first_page") or "").strip()
        lp = str(b.get("last_page") or "").strip()
        if fp and lp and fp == lp and not fp.endswith(".e1") and (refs is None or refs < 5):
            return False

    return True

def resolve_authorship(author, include_non_education=False, *, affiliation_map=None,
                       aliases=None, institution_metadata=None, umbrellas=None, year=None):
    """Shared Biology resolution, including the medical school merges."""
    insts = author.get("institutions") or []
    if not insts and affiliation_map:
        raw = author.get("raw_affiliations") or author.get("raw_affiliation_strings") or []
        insts = resolve_raw_affiliations(raw, affiliation_map)
    valid_targets = {}
    aliases = aliases or {}
    listed = set()
    if umbrellas is not None:
        for institution in insts:
            iid = institution_id(institution.get("id"))
            if iid:
                listed.add(aliases.get(iid, (iid, None))[0])

    for i in insts:
        iid = institution_id(i.get("id"))
        if not iid:
            continue
        itype = type_corrections().get(iid, i.get("type"))
        canonical_id, canonical_name = aliases.get(iid, (iid, None))
        umbrella_targets = umbrellas.targets(canonical_id, year) if umbrellas is not None else None
        if umbrella_targets:
            named_targets = [target for target in umbrella_targets if target.id in listed]
            for target in named_targets or umbrella_targets:
                valid_targets[target.id] = {
                    "name": target.name, "country": target.country, "type": "education",
                }
            continue
        target_id = canonical_id
        if umbrella_targets is None:
            target_id = INSTITUTION_ROLLUP.get(canonical_id, canonical_id)
        target_name = CANONICAL_NAMES.get(target_id) or canonical_name or i.get("display_name") or target_id
        target_country = i.get("country_code")
        if not target_country and institution_metadata:
            target_country = institution_metadata.get(target_id, {}).get("country_code")

        is_academic = (
            itype == "education"
            or target_id in ACADEMIC_ALLOWLIST
            or target_id in INSTITUTION_ROLLUP.values()
        )

        if include_non_education or is_academic:
            valid_targets[target_id] = {
                "name": target_name,
                "country": target_country,
                "type": "education" if is_academic else itype,
            }

    return valid_targets


def run_aggregation(cache_dir, areas_path, out_dir, include_non_education=False, venues=None, years=None,
                    umbrellas=None):
    os.makedirs(out_dir, exist_ok=True)
    registry = load_registry(areas_path)
    affiliation_map = prepare_affiliation_map(load_affiliation_map())
    aliases = canonical_aliases(load_aliases())
    # The same curated non-research exclusions every field uses.
    excluded = load_exclusions()
    with open(os.path.join(REPO_ROOT, "data", "institutions.json"), encoding="utf-8") as f:
        institution_metadata = json.load(f)["by_id"]

    venue_to_areas = defaultdict(list)
    for akey, ainfo in registry["areas"].items():
        for v in ainfo["venues"]:
            venue_to_areas[v["key"]].append(akey)

    # Trackers
    # (inst_id, area, year) -> {pub_count, adj_count}
    inst_area_year = defaultdict(lambda: {"pub_count": 0, "adjusted_count": 0.0})
    # (inst_id, venue, year) -> {pub_count, adj_count}
    inst_venue_year = defaultdict(lambda: {"pub_count": 0, "adjusted_count": 0.0})
    inst_meta = {}

    total_works = 0
    research_works = 0
    total_authorships = 0
    credited_authorships = 0

    if venues:
        target_venues = [v for v in venues if os.path.isdir(os.path.join(cache_dir, v))]
    else:
        target_venues = sorted(venue_to_areas)
    year_filter = {int(y) for y in years} if years is not None else None
    for v in target_venues:
        vdir = os.path.join(cache_dir, v)
        if not os.path.isdir(vdir):
            continue
        assigned_areas = venue_to_areas.get(v, ["elite_bio"])

        for ystr in sorted(os.listdir(vdir)):
            ydir = os.path.join(vdir, ystr)
            wfile = os.path.join(ydir, "works.jsonl")
            if not os.path.isfile(wfile):
                continue
            try:
                year = int(ystr)
            except ValueError:
                continue
            if year_filter is not None and year not in year_filter:
                continue

            with open(wfile, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    w = json.loads(line)
                    total_works += 1

                    if not is_research_article(w, v) or work_key(w, v, ystr) in excluded:
                        continue
                    research_works += 1

                    authorships = w.get("authorships", [])
                    num_authors = len(authorships)
                    if num_authors == 0:
                        continue

                    share_per_author = 1.0 / num_authors

                    for a in authorships:
                        total_authorships += 1
                        valid_targets = resolve_authorship(
                            a, include_non_education, affiliation_map=affiliation_map,
                            aliases=aliases, institution_metadata=institution_metadata, umbrellas=umbrellas, year=year,
                        )

                        if not valid_targets:
                            continue
                        credited_authorships += 1

                        # Split author's share evenly across distinct target institutions
                        split_share = share_per_author / len(valid_targets)

                        for target_id, target_info in valid_targets.items():
                            if target_id not in inst_meta or (inst_meta[target_id]["name"].startswith("http") and not target_info["name"].startswith("http")):
                                inst_meta[target_id] = target_info

                            # Credit each area the venue belongs to
                            for area in assigned_areas:
                                inst_area_year[(target_id, area, year)]["pub_count"] += 1
                                inst_area_year[(target_id, area, year)]["adjusted_count"] += split_share

                            inst_venue_year[(target_id, v, year)]["pub_count"] += 1
                            inst_venue_year[(target_id, v, year)]["adjusted_count"] += split_share

    suffix = "_all_insts" if include_non_education else "_edu_only"
    out_csv = os.path.join(out_dir, f"inst-area-year{suffix}.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["institution_id", "institution_name", "country", "type", "area", "year", "pub_count", "adjusted_count"])
        for (iid, area, year), vals in sorted(inst_area_year.items(), key=lambda x: (x[0][1], x[0][2], -x[1]["adjusted_count"])):
            meta = inst_meta.get(iid, {"name": iid, "country": "", "type": "education"})
            writer.writerow([
                iid,
                meta["name"],
                meta.get("country", ""),
                meta.get("type", "education"),
                area,
                year,
                vals["pub_count"],
                round(vals["adjusted_count"], 5)
            ])

    venue_csv = os.path.join(out_dir, f"inst-venue-year{suffix}.csv")
    with open(venue_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["institution_id", "institution_name", "country", "type", "area", "venue", "year", "pub_count", "adjusted_count"])
        for (iid, v, year), vals in sorted(inst_venue_year.items(), key=lambda x: (x[0][1], x[0][2], -x[1]["adjusted_count"])):
            meta = inst_meta.get(iid, {"name": iid, "country": "", "type": "education"})
            writer.writerow([
                iid,
                meta["name"],
                meta.get("country", ""),
                meta.get("type", "education"),
                venue_to_areas.get(v, ["biosciences"])[0],
                v,
                year,
                vals["pub_count"],
                round(vals["adjusted_count"], 5)
            ])

    # Summary table across all years (using elite_bio or total adjusted count)
    summary = defaultdict(lambda: {"pub_count": 0, "adjusted_count": 0.0})
    for (iid, area, year), vals in inst_area_year.items():
        summary[iid]["pub_count"] += vals["pub_count"]
        summary[iid]["adjusted_count"] += vals["adjusted_count"]

    summary_csv = os.path.join(out_dir, f"rankings_summary{suffix}.csv")
    with open(summary_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["rank", "institution_id", "institution_name", "country", "type", "pub_count", "adjusted_count"])
        ranked = sorted(summary.items(), key=lambda x: -x[1]["adjusted_count"])
        for rank, (iid, vals) in enumerate(ranked, 1):
            meta = inst_meta.get(iid, {"name": iid, "country": "", "type": "education"})
            writer.writerow([
                rank,
                iid,
                meta["name"],
                meta.get("country", ""),
                meta.get("type", "education"),
                vals["pub_count"],
                round(vals["adjusted_count"], 5)
            ])

    print(f"\n[{'All Institutions' if include_non_education else 'Universities Only'}]")
    print(f"  Processed {total_works} total works ({research_works} research articles after front-matter filter).")
    print(f"  Credited {credited_authorships}/{total_authorships} author slots.")
    print(f"  Wrote {out_csv} and {summary_csv}")
    print("  Top 10 Institutions:")
    ranked = sorted(summary.items(), key=lambda x: -x[1]["adjusted_count"])
    for rank, (iid, vals) in enumerate(ranked[:10], 1):
        meta = inst_meta.get(iid, {"name": iid, "country": "", "type": "education"})
        print(f"    {rank:2d}. {meta['name']} ({meta.get('country', '')}, {meta.get('type', '')}): {vals['adjusted_count']:.2f} score ({vals['pub_count']} papers)")

    return research_works


def main():
    parser = argparse.ArgumentParser(description="Aggregate Biosciences works.")
    add_field_argument(parser, default="biology")
    parser.add_argument("--cache-dir", default=None)
    parser.add_argument("--areas-json", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    field_cfg = get_field(args.field) if args.field else get_field("biology")
    cache_dir = args.cache_dir or field_cfg.cache_path
    areas_json = args.areas_json or field_cfg.areas_path
    out_dir = args.out_dir or OUT_DIR

    print("Running aggregation in both modes (Universities Only and All Research Institutions)...")
    run_aggregation(cache_dir, areas_json, out_dir, include_non_education=False)
    run_aggregation(cache_dir, areas_json, out_dir, include_non_education=True)

if __name__ == "__main__":
    main()
