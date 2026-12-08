"""A symlinked cache entry commits a local path instead of the data behind it."""
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class CacheHasNoSymlinks(unittest.TestCase):
    def test_tracked_cache_entries_are_regular_files(self):
        listing = subprocess.run(["git", "ls-files", "-s", "--", "cache", "cache_biosciences"],
                                 cwd=ROOT, check=True, capture_output=True, text=True).stdout
        links = [line.split("\t", 1)[1] for line in listing.splitlines() if line.startswith("120000 ")]
        self.assertEqual(links, [])


if __name__ == "__main__":
    unittest.main()
