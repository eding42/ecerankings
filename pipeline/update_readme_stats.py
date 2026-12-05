#!/usr/bin/env python3
"""Update the README dataset table from the three release manifests."""
import argparse
import hashlib
import json
from pathlib import Path

from fields import load_fields

ROOT = Path(__file__).resolve().parents[1]
START = '<!-- BEGIN DATASET STATS -->'
END = '<!-- END DATASET STATS -->'
SITES = {
    'ece': ('[ECERankings](https://ecerankings.eding.dev/)', 'ECE journals & conferences'),
    'biology': ('[BiologyRankings](https://ecerankings.eding.dev/biology/)',
                'Biosciences & biomedical journals'),
    'earth-space': ('[EarthSpaceRankings](https://ecerankings.eding.dev/earth-space/)',
                    'Astronomy, planetary, geo & climate'),
}
# The archived Biology release predates aggregation metrics in its manifest.
# The fallback is valid only for that exact release.
LEGACY_BIOLOGY_MANIFEST = '5fd79ede84d6a3569442a65878ec8248565d22038913e2c0fdc51f44212f9ecd'
LEGACY_BIOLOGY_PAPERS = 267604


def stats_row(field_id, release):
    manifest_bytes = (release / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    validation = manifest['validation']
    if manifest['field'] != field_id or validation['status'] != 'passed':
        raise ValueError(f'{release} must contain a passing {field_id} release')
    registry = json.loads((release / 'areas.json').read_bytes())['areas']
    venues = {venue['key'] for area in registry.values() for venue in area['venues']}
    papers = ((manifest.get('aggregation') or {}).get('metrics') or {}).get('works')
    if papers is None:
        if field_id != 'biology' or hashlib.sha256(manifest_bytes).hexdigest() != LEGACY_BIOLOGY_MANIFEST:
            raise ValueError(f'{release}/manifest.json lacks a work count')
        papers = LEGACY_BIOLOGY_PAPERS
    site, scope = SITES[field_id]
    return (f"| {site} | {scope} | {len(registry):,} areas · {len(venues):,} venues | "
            f"{papers:,} | {validation['aggregate_rows']:,} | {validation['institutions']:,} |")


def render_readme(root, content, candidate=None):
    if content.count(START) != 1 or content.count(END) != 1 or content.index(START) > content.index(END):
        raise ValueError('README must contain one dataset stats block')
    fields = load_fields(repo_root=root)
    rows = [
        '| Site | Scope | Venues | Papers | Entries | Institutions |',
        '|---|---|---:|---:|---:|---:|',
    ]
    for field_id in SITES:
        release = candidate[1] if candidate and candidate[0] == field_id else root / fields[field_id].site_data_dir
        rows.append(stats_row(field_id, release))
    before, _, remainder = content.partition(START)
    _, _, after = remainder.partition(END)
    return before + START + '\n\n' + '\n'.join(rows) + '\n\n' + END + after


def write_readme(path, content):
    if path.read_text(encoding='utf-8') != content:
        temporary = path.with_name(path.name + '.release-tmp')
        temporary.write_text(content, encoding='utf-8')
        temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail if the README stats are stale')
    args = parser.parse_args()
    path = ROOT / 'README.md'
    try:
        current = path.read_text(encoding='utf-8')
        updated = render_readme(ROOT, current)
        if args.check and updated != current:
            raise ValueError('README stats are stale. Run python3 pipeline/update_readme_stats.py')
        if not args.check:
            write_readme(path, updated)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f'{error}\n')


if __name__ == '__main__':
    main()
