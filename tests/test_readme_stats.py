import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from update_readme_stats import render_readme


class ReadmeStatsTests(unittest.TestCase):
    def test_readme_stats_match_released_data(self):
        current = (ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertEqual(
            current,
            render_readme(ROOT, current),
            'README stats are stale. Run python3 pipeline/update_readme_stats.py',
        )
