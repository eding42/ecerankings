#!/usr/bin/env python3
"""Stage issue/track-scoped HCI editions using explicit DOI membership.

Ordinary CHI/UIST proceedings use refresh_conferences.py. Mixed proceedings
and journal issues use this adapter: membership comes from the registry's
reviewable DOI lists, never from a fuzzy search or an author's profile.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import time
import unicodedata

if __package__:
    from . import refresh_conferences as rc
else:
    import refresh_conferences as rc

ROOT = Path(__file__).resolve().parents[1]


def name_parts(name):
    text = unicodedata.normalize('NFKD', rc.decode_crossref_text(name or '').casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.findall(r'[a-z]+', text.replace("'", '').replace('’', ''))


def compatible_names(left, right):
    a, b = name_parts(left), name_parts(right)
    if len(a) < 2 or len(b) < 2 or a[-1] != b[-1]:
        return a == b and bool(a)

    def token_match(x, y):
        return x == y or (len(x) == 1 and y.startswith(x)) or (len(y) == 1 and x.startswith(y))

    if not token_match(a[0], b[0]):
        return False
    # Missing middle names are compatible; conflicting expanded names are not.
    short, long = sorted((a[1:-1], b[1:-1]), key=len)
    j = 0
    for token in long:
        if j < len(short) and token_match(short[j], token):
            j += 1
    return j == len(short)


def compatible_bylines(cached, fresh):
    """Require complete order-preserving and unambiguous author matches."""
    if not cached or len(cached) != len(fresh):
        return False
    a = [x.get('author_name') for x in cached]
    b = [x.get('author_name') for x in fresh]
    return all(compatible_names(x, y) for x, y in zip(a, b)) and all(
        sum(compatible_names(x, y) for y in b) == 1 for x in a
    ) and all(sum(compatible_names(x, y) for x in a) == 1 for y in b)


def member_dois(entry):
    values = entry.get('membership_dois')
    if not values or not entry.get('membership_evidence'):
        raise rc.RefreshError('Missing explicit DOI membership or its evidence')
    dois = [rc.norm_doi(d) for d in values]
    if any(not d.startswith('10.') for d in dois) or len(set(dois)) != len(dois):
        raise rc.RefreshError('Invalid or repeated membership DOI')
    if entry.get('count') != len(dois):
        raise rc.RefreshError('Registered count differs from explicit DOI membership')
    return set(dois)


def load_membership(entry, registry_path):
    """Resolve a versioned membership document without bloating areas.json."""
    filename = entry.get('membership_file')
    if not filename:
        return entry
    root = Path(registry_path).resolve().parent
    path = (root / filename).resolve()
    if root not in path.parents:
        raise rc.RefreshError('Membership file must be inside the registry data directory')
    membership = json.loads(path.read_text())
    if membership.get('count') != entry.get('count'):
        raise rc.RefreshError('Membership file count differs from registry')
    return {**entry, **membership}


def select_members(items, entry, year):
    """Require every registered DOI and retain only that explicit membership."""
    expected = member_dois(entry)
    selected = {}
    for item in items:
        doi = rc.norm_doi(item.get('DOI'))
        if doi not in expected:
            continue
        if item.get('type') not in ('journal-article', 'proceedings-article'):
            raise rc.RefreshError(f'Non-article DOI in membership: {doi}')
        signature = json.dumps(item, sort_keys=True, ensure_ascii=False)
        if doi in selected and signature != selected[doi][0]:
            raise rc.RefreshError(f'Conflicting metadata for {doi}')
        if not (item.get('title') and item.get('author')):
            raise rc.RefreshError(f'Member lacks title or authors: {doi}')
        selected[doi] = (signature, item)
    missing = expected - selected.keys()
    if missing:
        raise rc.RefreshError(f'{len(missing)} registered DOI(s) missing from metadata: {sorted(missing)[:3]}')
    works = []
    for doi in sorted(selected):
        work = rc.crossref_to_work(selected[doi][1], year)
        work['membership_authority'] = entry['membership_evidence']
        works.append(work)
    return works


def fetch_metadata(entry, state):
    """Fetch complete declared exact queries, with pagination accounting."""
    queries = entry.get('crossref_queries')
    if not queries:
        raise rc.RefreshError('Missing Crossref metadata queries')
    items = []
    for query in queries:
        # Discovery must resolve names first. Never harvest fuzzy search hits.
        if set(query) != {'filter'}:
            raise rc.RefreshError('Metadata queries must contain only an exact filter')
        cursor = '*'
        seen = set()
        count = 0
        total = None
        while cursor:
            if cursor in seen:
                raise rc.RefreshError('Repeated Crossref cursor')
            seen.add(cursor)
            msg = rc.crossref_page({**query, 'rows': '1000', 'cursor': cursor}, state)['message']
            if total is None:
                total = msg['total-results']
            elif total != msg['total-results']:
                raise rc.RefreshError('Crossref total changed while paging')
            batch = msg.get('items') or []
            count += len(batch)
            items.extend(batch)
            if count == total:
                break
            if count > total or not batch or not msg.get('next-cursor'):
                raise rc.RefreshError('Crossref pagination count mismatch')
            cursor = msg['next-cursor']
    return items


def validate_staged(works, entry, year):
    if not works or len(works) != entry.get('count'):
        raise rc.RefreshError('Staged work count differs from registered membership')
    dois = [rc.norm_doi(w.get('doi')) for w in works]
    if len(set(dois)) != len(dois) or any(not d for d in dois):
        raise rc.RefreshError('Staged DOI missing or repeated')
    if any(w.get('publication_year') != year for w in works):
        raise rc.RefreshError('Staged publication year mismatch')
    if entry.get('membership_dois'):
        if set(dois) != member_dois(entry):
            raise rc.RefreshError('Staged DOI set differs from explicit membership')
    else:
        prefix = entry.get('doi_prefix')
        if entry.get('source') != 'crossref' or not prefix or any(not d.startswith(prefix.lower()) for d in dois):
            raise rc.RefreshError('Staged DOI outside registered proceedings prefix')
    return works


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    os.replace(tmp, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--areas-json', default=str(ROOT / 'data/areas.json'))
    ap.add_argument('--output', required=True)
    ap.add_argument('--report', required=True)
    ap.add_argument('--venue', action='append', required=True)
    current_year = time.gmtime().tm_year
    ap.add_argument('--years', nargs=2, type=int, default=(current_year - 10, current_year - 1))
    ap.add_argument('--metadata-dir', help='Reuse discovery arrays; explicit DOI completeness is still required')
    ap.add_argument('--no-enrich', action='store_true')
    ap.add_argument('--enrich-existing', action='store_true', help='Validate and enrich already staged conference/issue files')
    ap.add_argument('--oa-call-limit', type=int, default=1000)
    args = ap.parse_args(argv)
    if args.years[0] > args.years[1]:
        ap.error('Year range must be increasing')
    output = Path(args.output).resolve()
    if output == ROOT / 'cache' or ROOT / 'cache' in output.parents:
        ap.error('Use an isolated output tree, not the live cache')
    if not 0 <= args.oa_call_limit <= rc.OA_LIMIT_DEFAULT:
        ap.error('OpenAlex call limit outside supported range')
    registry = json.loads(Path(args.areas_json).read_text())
    venues = {v['key']: v for a in registry['areas'].values() for v in a['venues']}
    unknown = set(args.venue) - venues.keys()
    if unknown:
        ap.error(f'Unknown venues: {sorted(unknown)}')
    state = {'oa_calls': 0, 'oa_limit': args.oa_call_limit, 'crossref_calls': 0}
    report = {'schema_version': 1, 'output_cache': str(output), 'years': args.years, 'results': []}
    key = rc.oa_key()
    for venue in args.venue:
        for year in range(args.years[0], args.years[1] + 1):
            entry = venues[venue].get('years', {}).get(str(year), {})
            row = {'venue': venue, 'year': year, 'status': 'blocked', 'works': None,
                   'checksum_sha256': None, 'gaps': []}
            target = output / venue / str(year) / 'works.jsonl'
            try:
                entry = load_membership(entry, args.areas_json)
                if args.enrich_existing:
                    works = validate_staged(rc.read_works(target), entry, year)
                    row['input_checksum_sha256'] = rc.checksum(target)
                else:
                    member_dois(entry)
                    local = Path(args.metadata_dir) / venue / f'{year}.json' if args.metadata_dir else None
                    if local and local.is_file():
                        raw = local.read_bytes()
                        items = json.loads(raw)
                        if not isinstance(items, list):
                            raise rc.RefreshError('Discovery metadata must be an array')
                        row['metadata_path'] = str(local)
                        row['metadata_sha256'] = hashlib.sha256(raw).hexdigest()
                    else:
                        items = fetch_metadata(entry, state)
                    works = select_members(items, entry, year)
                if not args.no_enrich:
                    partial_before = len(state.get('enrichment_partial_batches', []))
                    works = rc.enrich_crossref(works, state, key, byline_matcher=compatible_bylines)
                    partial = state.get('enrichment_partial_batches', [])[partial_before:]
                    row['enrichment_status'] = 'partial' if partial else 'complete'
                    row['enrichment_gaps'] = partial
                else:
                    row['enrichment_status'] = 'not-requested'
                rc.write_atomic(target, works)
                slots = sum(rc.coverage(w)[1] for w in works)
                row.update(status='complete', works=len(works), path=str(target),
                           checksum_sha256=rc.checksum(target), author_slots=slots,
                           affiliated_slots=sum(rc.coverage(w)[0] for w in works),
                           resolved_slots=sum(bool(a.get('institutions')) for w in works for a in w['authorships']),
                           membership_evidence=entry.get('membership_evidence') or {
                               'container_title': entry.get('container_title'), 'doi_prefix': entry.get('doi_prefix')})
                if entry.get('membership_gaps'):
                    row['gaps'] = entry['membership_gaps']
                    row['membership_status'] = 'candidate'
                else:
                    row['membership_status'] = 'reconciled'
            except Exception as exc:
                # A failed rerun must not leave an old file looking current.
                if target.exists():
                    target.unlink()
                row['gaps'] = [f'{type(exc).__name__}: {exc}']
            report['results'].append(row)
            report.update(generated_at_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                          openalex_calls=state['oa_calls'], crossref_calls=state['crossref_calls'],
                          blocked_count=sum(r['status'] == 'blocked' for r in report['results']))
            write_report(Path(args.report), report)
            print(f"{venue}/{year}: {row['status']} ({row['works']} works)", flush=True)
    return int(bool(report['blocked_count']))


if __name__ == '__main__':
    raise SystemExit(main())
