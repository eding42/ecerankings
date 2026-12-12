"""Export display names for the reviewed Biology units in the published release."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIOLOGY = ROOT / 'site/biology'


def unit_names():
    decisions = json.loads((BIOLOGY / 'data/institution-umbrellas.json').read_text())['decisions']
    with (ROOT / 'data/institution-units.csv').open(newline='') as stream:
        names = {row['unit_id']: row['unit_name'] for row in csv.DictReader(stream)}
    return {row['unit_id']: names[row['unit_id']] for row in decisions if row['targets']}


if __name__ == '__main__':
    (BIOLOGY / 'unit-names.json').write_text(
        json.dumps(unit_names(), ensure_ascii=False, sort_keys=True, indent=2) + '\n')
