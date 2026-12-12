import json
import unittest

from pipeline.biology_unit_names import BIOLOGY, unit_names


class BiologyUnitNamesTest(unittest.TestCase):
    def test_published_names_match_reviewed_units(self):
        self.assertEqual(
            json.loads((BIOLOGY / 'unit-names.json').read_text()),
            unit_names(),
            'Regenerate the Biology display names with python3 pipeline/biology_unit_names.py',
        )
