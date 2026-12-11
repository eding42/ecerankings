"""Load time-bounded, source-reviewed targets for a staged ranking scenario."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


ID = re.compile(r'https://openalex\.org/I[0-9]+\Z')
BIOLOGY_RULES = 'data/institution-umbrellas-biology.json'
RELEASE_ARTIFACT = 'institution-umbrellas.json'


@dataclass(frozen=True)
class University:
    id: str
    name: str
    country: str


@dataclass(frozen=True)
class Rule:
    start: int
    end: int
    targets: tuple[University, ...]


class Umbrellas:
    def __init__(self, path):
        document = json.loads(Path(path).read_text(encoding='utf-8'))
        if document['field'] != 'biology' or document['schema_version'] != 1:
            raise ValueError('Expected version 1 Biology umbrella decisions')
        self.rules = defaultdict(list)
        self.years = (document['from_year'], document['to_year'])
        for decision in document['decisions']:
            unit = decision['unit_id']
            start, end = decision['from_year'], decision['to_year']
            targets = tuple(University(**target) for target in decision['targets'])
            if not ID.fullmatch(unit) or not self.years[0] <= start <= end <= self.years[1]:
                raise ValueError(f'Invalid umbrella interval for {unit}')
            if len({target.id for target in targets}) != len(targets):
                raise ValueError(f'Duplicate umbrella targets for {unit}')
            for target in targets:
                if (not ID.fullmatch(target.id) or target.id == unit or not target.name.strip()
                        or not re.fullmatch('[A-Z]{2}', target.country)):
                    raise ValueError(f'Invalid umbrella target for {unit}: {target}')
            if any(start <= rule.end and rule.start <= end for rule in self.rules[unit]):
                raise ValueError(f'Overlapping umbrella intervals for {unit}')
            self.rules[unit].append(Rule(start, end, targets))

    def targets(self, unit, year):
        for rule in self.rules.get(unit, ()):
            if rule.start <= year <= rule.end:
                return rule.targets
        return None
