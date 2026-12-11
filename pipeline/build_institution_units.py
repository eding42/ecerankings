#!/usr/bin/env python3
"""Build data/institution-units.csv: every institution filed under a university.

See docs/institution-umbrella-plan.md. A unit is any institution seen in a
field's papers whose OpenAlex lineage has a university above it. The table
records the default action from the credit rules; reviewed rows are kept when
the table is rebuilt. Network: sends only institution IDs and the API key.

    python3 pipeline/build_institution_units.py --cache-root <repo with LFS data> \
        --snapshot .tmp/openalex-institutions.jsonl [--env <path to .env>]
"""
import argparse
import collections
import csv
import datetime
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from aggregate_biosciences import ACADEMIC_ALLOWLIST, MEDICAL_SCHOOLS  # noqa: E402

PREFIX = 'https://openalex.org/'
YEARS = range(2016, 2026)
COLUMNS = ['unit_id', 'unit_name', 'unit_type', 'country', 'parent_ids', 'parent_names',
           'fields', 'author_rows', 'action', 'basis', 'evidence_url', 'reviewed_on', 'note']


def full(value):
    return value if value.startswith('http') else PREFIX + value


def seen_institutions(cache_root):
    """Author-affiliation rows per institution and the fields it appears in."""
    rows, fields = collections.Counter(), collections.defaultdict(set)
    config = json.loads((ROOT / 'data/fields.json').read_text())['fields']
    for field, settings in config.items():
        areas = json.loads((ROOT / settings['areas_file']).read_text())['areas']
        venues = {v['key'] for a in areas.values() for v in a.get('venues', [])}
        for venue in sorted(venues):
            for year in YEARS:
                path = cache_root / settings['cache_dir'] / venue / str(year) / 'works.jsonl'
                if not path.is_file():
                    continue
                with path.open(encoding='utf-8') as handle:
                    for line in handle:
                        for author in json.loads(line).get('authorships') or []:
                            for inst in author.get('institutions') or []:
                                if inst.get('id'):
                                    key = full(inst['id'])
                                    rows[key] += 1
                                    fields[key].add(field)
    return rows, fields


def api_key(env_path):
    for line in env_path.read_text().splitlines():
        if line.startswith('OPENALEX_API_KEY='):
            return line.split('=', 1)[1].strip().strip('"\'')
    raise SystemExit('OPENALEX_API_KEY not found')


def fetch(ids, snapshot, key):
    """Append records for any ID not yet in the snapshot; return all records by ID."""
    records = {}
    if snapshot.is_file():
        for line in snapshot.read_text(encoding='utf-8').splitlines():
            record = json.loads(line)
            records[record['id']] = record
    wanted = sorted(set(ids) - records.keys())
    snapshot.parent.mkdir(parents=True, exist_ok=True)
    with snapshot.open('a', encoding='utf-8') as out:
        for start in range(0, len(wanted), 100):
            batch = [i.removeprefix(PREFIX) for i in wanted[start:start + 100]]
            query = urllib.parse.urlencode({
                'filter': 'openalex:' + '|'.join(batch), 'per-page': 100, 'api_key': key,
                'select': 'id,display_name,type,country_code,lineage,homepage_url'})
            for attempt in range(5):
                try:
                    with urllib.request.urlopen(f'https://api.openalex.org/institutions?{query}', timeout=60) as response:
                        results = json.load(response)['results']
                    break
                except OSError as error:
                    # Never print the URL: it carries the key.
                    if attempt == 4:
                        raise SystemExit(f'OpenAlex request failed: {getattr(error, "code", type(error).__name__)}')
                    time.sleep(2 ** attempt)
            for record in results:
                records[record['id']] = record
                out.write(json.dumps(record, ensure_ascii=False) + '\n')
    return records


def nearest_parents(unit, records):
    """Universities above a unit, dropping any that sit above another of them.

    OpenAlex does not order `lineage`, so compare ancestor sets.
    """
    def ancestors(i):
        return {full(p) for p in records.get(i, {}).get('lineage') or []} - {i}

    universities = {p for p in ancestors(unit) if records.get(p, {}).get('type') == 'education'}
    return sorted(p for p in universities if not any(p in ancestors(q) for q in universities))


def build(rows, fields, records, existing):
    reviewed = {full(school): full(university) for university, _, schools in MEDICAL_SCHOOLS for school, _ in schools}
    table = []
    for unit in sorted(rows, key=lambda i: (-rows[i], i)):
        parents = nearest_parents(unit, records)
        if not parents:
            continue
        record = records[unit]
        row = {
            'unit_id': unit, 'unit_name': record['display_name'], 'unit_type': record.get('type') or '',
            'country': record.get('country_code') or '', 'parent_ids': '|'.join(parents),
            'parent_names': '|'.join(records[p]['display_name'] for p in parents),
            'fields': '|'.join(sorted(fields[unit])), 'author_rows': rows[unit],
            'action': 'rollup', 'basis': 'rule', 'evidence_url': '', 'reviewed_on': '', 'note': '',
        }
        if unit in reviewed:
            row.update(basis='reviewed', parent_ids=reviewed[unit],
                       parent_names=records.get(reviewed[unit], {}).get('display_name', ''),
                       note='MEDICAL_SCHOOLS')
        elif row['unit_type'] == 'education' or unit in ACADEMIC_ALLOWLIST:
            row['action'] = 'separate'
        previous = existing.get(unit)
        if previous and previous['basis'] == 'reviewed':
            row.update({k: previous[k] for k in ('action', 'basis', 'evidence_url', 'reviewed_on', 'note', 'parent_ids', 'parent_names')})
        table.append(row)
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache-root', type=pathlib.Path, default=ROOT)
    parser.add_argument('--snapshot', type=pathlib.Path, required=True)
    parser.add_argument('--env', type=pathlib.Path, default=ROOT / '.env')
    parser.add_argument('--out', type=pathlib.Path, default=ROOT / 'data/institution-units.csv')
    args = parser.parse_args()

    rows, fields = seen_institutions(args.cache_root)
    if not rows:
        raise SystemExit('No cached works found; --cache-root needs materialized Git LFS data')
    key = api_key(args.env)
    records = fetch(rows, args.snapshot, key)
    # Parents may never appear on a paper themselves; follow lineage until closed.
    while True:
        parents = {full(p) for r in list(records.values()) for p in r.get('lineage') or []}
        missing = parents - records.keys()
        before = len(records)
        records = fetch(parents, args.snapshot, key) if missing else records
        if len(records) == before:
            break
    existing = {}
    if args.out.is_file():
        with args.out.open(encoding='utf-8', newline='') as handle:
            existing = {r['unit_id']: r for r in csv.DictReader(handle)}
    table = build(rows, fields, records, existing)
    with args.out.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, COLUMNS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(table)
    not_returned = len(set(rows) - records.keys())
    counts = collections.Counter((r['action'], r['basis']) for r in table)
    print(f'{datetime.date.today()}: {len(rows)} institutions on papers, {not_returned} not returned by OpenAlex')
    print(f'{len(table)} units -> {args.out}')
    for (action, basis), n in sorted(counts.items()):
        print(f'  {action} ({basis}): {n}')


if __name__ == '__main__':
    main()
